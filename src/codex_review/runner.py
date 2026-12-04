"""Run one independent Codex review of ``base..candidate`` and gate its answer.

One invocation makes at most one real Codex call and never retries. Every
refusal before the call leaves the ledger untouched; once the reservation is
durable, the call is recorded with its result even if the run is interrupted.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import signal
import subprocess
import tempfile
import time
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from codex_review.contract import SCHEMA_PATH, validate_response
from codex_review.git_context import (
    ContextRefused,
    clone_state,
    create_isolated_clone,
    is_ancestor_or_equal,
    repository_root,
    verify_review_context,
    worktree_snapshot,
)
from codex_review.policy import (
    ExecutionPolicy,
    Ledger,
    LedgerRefused,
    ResultRecord,
    ensure_ledger_location,
    open_ledger,
)
from codex_review.sandbox import (
    codex_process_env,
    permission_overrides,
    run_preflight,
    shell_environment_overrides,
)

MODEL_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,63}$")
REASONING_EFFORTS = frozenset({"minimal", "low", "medium", "high", "xhigh"})
MAX_FOCUS_LENGTH = 2000
STALE_TOLERANCE_NS = 1_000_000_000
_TOKENS_PATTERN = re.compile(r"tokens used\s*\n\s*([0-9][0-9.,]*)")


@dataclass(frozen=True)
class ReviewRequest:
    repo: Path
    ledger_path: Path
    mission_id: str
    base_sha: str
    candidate_sha: str
    handoff: str
    policy: ExecutionPolicy
    codex_bin: str = "codex"
    model: str | None = None
    reasoning_effort: str | None = None
    focus: str | None = None


@dataclass(frozen=True)
class ReviewOutcome:
    status: str
    errors: tuple[str, ...] = ()
    verdict: str | None = None
    call: int | None = None
    run_dir: str | None = None
    exit_code: int | None = None
    duration_s: float | None = None
    tokens: int | None = None
    response: dict[str, Any] | None = None

    def to_json(self) -> dict[str, Any]:
        document = asdict(self)
        document["errors"] = list(self.errors)
        return document


@dataclass(frozen=True)
class ProcessResult:
    exit_code: int | None
    timed_out: bool
    duration_s: float
    started_ns: int


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def build_prompt(*, base_sha: str, candidate_sha: str, handoff: str, focus: str | None) -> str:
    focus_line = f"- foco adicional: {focus}\n" if focus else ""
    return (
        "Voce e o revisor independente definido na secao 1 de docs/ENGINEERING_WORKFLOW.md. "
        "Revise o intervalo base..candidato abaixo conforme as secoes 6 e 7 do workflow.\n\n"
        f"- base_sha: {base_sha}\n"
        f"- candidate_sha: {candidate_sha}\n"
        f"- handoff: {handoff} (registro do incremento com especificacao, criterios de "
        "aceite, gates e findings pendentes)\n"
        f"{focus_line}\n"
        "Conclusoes do executor no handoff nao sao premissas: verifique por conta propria.\n"
        "Ambiente: o diretorio atual e um clone descartavel com HEAD no candidato, sob "
        "sandbox somente leitura e sem rede. Use somente comandos locais de leitura e nao "
        "tente acessar arquivos fora do clone.\n\n"
        "Responda no schema fornecido:\n"
        '- schema_version "1.0"; base_sha e candidate_sha exatamente como acima;\n'
        "- verdict: APPROVED sem findings BLOCKING ou IMPORTANT; CHANGES_REQUESTED com ao "
        "menos um; BLOCKED se nao for possivel concluir, com ao menos uma limitacao;\n"
        "- findings: id unico (reutilize o id de um finding anterior ainda aberto), "
        "severidade da secao 7, arquivo relativo, linha inteira >= 1 ou null, descricao, "
        "evidencia verificavel e correcao recomendada;\n"
        "- limitations: o que nao foi possivel verificar.\n"
    )


def _validate_request(request: ReviewRequest) -> None:
    if request.model is not None and not MODEL_PATTERN.match(request.model):
        raise ValueError(f"invalid model name {request.model!r}")
    if request.reasoning_effort is not None and request.reasoning_effort not in REASONING_EFFORTS:
        raise ValueError(f"invalid reasoning effort {request.reasoning_effort!r}")
    if request.focus is not None and len(request.focus) > MAX_FOCUS_LENGTH:
        raise ValueError(f"focus exceeds {MAX_FOCUS_LENGTH} characters")


def build_exec_argv(
    *,
    codex_bin: str,
    clone: Path,
    home: Path,
    schema_path: Path,
    output_path: Path,
    prompt: str,
    model: str | None,
    reasoning_effort: str | None,
) -> list[str]:
    if prompt.startswith("-"):
        raise ValueError("prompt must not start with '-'")
    model_args = ["--model", model] if model else []
    effort_args = ["-c", f'model_reasoning_effort="{reasoning_effort}"'] if reasoning_effort else []
    return [
        codex_bin,
        "--ask-for-approval",
        "never",
        "exec",
        "--ignore-user-config",
        "--ignore-rules",
        "--ephemeral",
        "--cd",
        str(clone),
        "--color",
        "never",
        *permission_overrides(home, select_default=True),
        *shell_environment_overrides(home),
        *model_args,
        *effort_args,
        "--output-schema",
        str(schema_path),
        "--output-last-message",
        str(output_path),
        prompt,
    ]


def parse_tokens(stderr: str) -> int | None:
    matches = _TOKENS_PATTERN.findall(stderr)
    if not matches:
        return None
    digits = re.sub(r"\D", "", matches[-1])
    return int(digits) if digits else None


def _kill_group(pgid: int, sig: signal.Signals) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(pgid, sig)


def run_process(
    argv: Sequence[str],
    *,
    cwd: Path,
    env: Mapping[str, str],
    stdout_path: Path,
    stderr_path: Path,
    timeout_s: float,
    kill_grace_s: float,
) -> ProcessResult:
    """Run without a shell in its own session; on timeout kill the whole group."""
    started_ns = time.time_ns()
    started = time.monotonic()
    timed_out = False
    with stdout_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
        process = subprocess.Popen(
            list(argv),
            cwd=cwd,
            env=dict(env),
            stdin=subprocess.DEVNULL,
            stdout=stdout,
            stderr=stderr,
            start_new_session=True,
        )
        try:
            exit_code: int | None = process.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            timed_out = True
            exit_code = None
            _kill_group(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=kill_grace_s)
            except subprocess.TimeoutExpired:
                _kill_group(process.pid, signal.SIGKILL)
                process.wait()
        finally:
            _kill_group(process.pid, signal.SIGKILL)
    return ProcessResult(exit_code, timed_out, time.monotonic() - started, started_ns)


def _check_response(
    output_path: Path, started_ns: int, request: ReviewRequest
) -> tuple[list[str], dict[str, Any] | None]:
    if not output_path.exists():
        return ["response file was not created"], None
    status = output_path.stat()
    if status.st_size == 0:
        return ["response file is empty"], None
    if status.st_mtime_ns < started_ns - STALE_TOLERANCE_NS:
        return ["response file is older than the run"], None
    try:
        raw = output_path.read_bytes().decode("utf-8")
    except UnicodeDecodeError as exc:
        return [f"response is not valid UTF-8: {exc}"], None
    except OSError as exc:
        return [f"response file could not be read: {exc}"], None
    result = validate_response(raw, base_sha=request.base_sha, candidate_sha=request.candidate_sha)
    return list(result.errors), result.document if result.accepted else None


def _prepare_run(request: ReviewRequest, repo: Path, run_root: Path | None) -> Path:
    run_dir = Path(tempfile.mkdtemp(prefix="codex-review-", dir=run_root))
    create_isolated_clone(repo, request.candidate_sha, run_dir / "repo")
    (run_dir / "home").mkdir(mode=0o700)
    shutil.copyfile(SCHEMA_PATH, run_dir / SCHEMA_PATH.name)
    return run_dir


def _execute(
    request: ReviewRequest,
    ledger: Ledger,
    repo: Path,
    environ: Mapping[str, str],
    run_root: Path | None,
) -> ReviewOutcome:
    try:
        _validate_request(request)
    except ValueError as exc:
        return ReviewOutcome("REQUEST_REFUSED", (str(exc),))
    ledger.ensure_can_call(
        mission_id=request.mission_id,
        policy=request.policy,
        repository=str(repo),
        candidate_sha=request.candidate_sha,
    )
    if not is_ancestor_or_equal(repo, ledger.header.base_sha, request.base_sha):
        raise LedgerRefused("base_sha is not a descendant of the mission base")
    verify_review_context(
        repo,
        base_sha=request.base_sha,
        candidate_sha=request.candidate_sha,
        handoff=request.handoff,
    )
    executor_before = worktree_snapshot(repo)
    run_dir = _prepare_run(request, repo, run_root)
    clone, home = run_dir / "repo", run_dir / "home"
    output_path = run_dir / "response.json"
    clone_before = clone_state(clone)
    env = codex_process_env(environ)
    errors = run_preflight(
        request.codex_bin,
        clone=clone,
        run_dir=run_dir,
        home=home,
        handoff=request.handoff,
        env=env,
    )
    if not errors and clone_state(clone) != clone_before:
        errors = ["sandbox preflight changed the isolated clone"]
    if errors or output_path.exists():
        return ReviewOutcome(
            "SANDBOX_REFUSED", tuple(errors or ["stale response file"]), run_dir=str(run_dir)
        )

    prompt = build_prompt(
        base_sha=request.base_sha,
        candidate_sha=request.candidate_sha,
        handoff=request.handoff,
        focus=request.focus,
    )
    (run_dir / "prompt.txt").write_text(prompt, encoding="utf-8")
    argv = build_exec_argv(
        codex_bin=request.codex_bin,
        clone=clone,
        home=home,
        schema_path=run_dir / SCHEMA_PATH.name,
        output_path=output_path,
        prompt=prompt,
        model=request.model,
        reasoning_effort=request.reasoning_effort,
    )
    call = ledger.reserve(
        base_sha=request.base_sha, candidate_sha=request.candidate_sha, started_at=_utc_now()
    )
    outcome = ReviewOutcome("PROCESS_FAILED", ("run interrupted",), call=call, run_dir=str(run_dir))
    try:
        process = run_process(
            argv,
            cwd=clone,
            env=env,
            stdout_path=run_dir / "stdout.log",
            stderr_path=run_dir / "stderr.log",
            timeout_s=request.policy.timeout_s,
            kill_grace_s=request.policy.kill_grace_s,
        )
        outcome = _evaluate(request, repo, run_dir, call, process, executor_before, clone_before)
    finally:
        ledger.record_result(
            ResultRecord(
                call=call,
                status=outcome.status,
                verdict=outcome.verdict,
                exit_code=outcome.exit_code,
                duration_s=round(outcome.duration_s or 0.0, 3),
                tokens=outcome.tokens,
                run_dir=str(run_dir),
                finished_at=_utc_now(),
            )
        )
        (run_dir / "outcome.json").write_text(json.dumps(outcome.to_json(), indent=2))
    return outcome


def _evaluate(
    request: ReviewRequest,
    repo: Path,
    run_dir: Path,
    call: int,
    process: ProcessResult,
    executor_before: str,
    clone_before: str,
) -> ReviewOutcome:
    stderr_path = run_dir / "stderr.log"
    stderr = stderr_path.read_text(errors="replace") if stderr_path.exists() else ""
    common: dict[str, Any] = {
        "call": call,
        "run_dir": str(run_dir),
        "exit_code": process.exit_code,
        "duration_s": round(process.duration_s, 3),
        "tokens": parse_tokens(stderr),
    }
    try:
        executor_changed = worktree_snapshot(repo) != executor_before
    except ContextRefused:
        executor_changed = True
    if executor_changed:
        return ReviewOutcome("WORKTREE_CHANGED", ("executor worktree changed",), **common)
    if process.timed_out:
        return ReviewOutcome("TIMEOUT", (f"timeout after {request.policy.timeout_s}s",), **common)
    if process.exit_code != 0:
        return ReviewOutcome(
            "PROCESS_FAILED", (f"codex exited with code {process.exit_code}",), **common
        )
    if clone_state(run_dir / "repo") != clone_before:
        return ReviewOutcome("CLONE_CHANGED", ("isolated clone changed",), **common)
    errors, document = _check_response(run_dir / "response.json", process.started_ns, request)
    if document is None:
        return ReviewOutcome("RESPONSE_REJECTED", tuple(errors), **common)
    return ReviewOutcome("ACCEPTED", (), verdict=document["verdict"], response=document, **common)


def run_review(
    request: ReviewRequest,
    *,
    environ: Mapping[str, str] | None = None,
    run_root: Path | None = None,
) -> ReviewOutcome:
    """Run a single gated review; refusals and failures are never approvals."""
    try:
        repo = repository_root(request.repo)
        ensure_ledger_location(request.ledger_path, repo)
        with open_ledger(request.ledger_path) as ledger:
            source = os.environ if environ is None else environ
            return _execute(request, ledger, repo, source, run_root)
    except LedgerRefused as exc:
        return ReviewOutcome("LEDGER_REFUSED", (str(exc),))
    except ContextRefused as exc:
        return ReviewOutcome("CONTEXT_REFUSED", (str(exc),))

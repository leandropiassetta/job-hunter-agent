"""End-to-end runner behavior with a fake Codex CLI and fictitious repositories."""

import json
import os
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from tests.codex_review_support import HANDOFF, PRIVATE_CONTENT, FakeCodex, ReviewRepo

import codex_review.runner as runner_module
from codex_review.git_context import worktree_snapshot
from codex_review.policy import ExecutionPolicy, MissionHeader, init_ledger, open_ledger
from codex_review.runner import (
    ProcessResult,
    ReviewRequest,
    build_exec_argv,
    build_prompt,
    parse_tokens,
    run_process,
    run_review,
)

FORBIDDEN = ("--sandbox", "workspace-write", "danger-full-access", "--dangerously")


def _response(repo: ReviewRepo, **overrides: Any) -> dict[str, Any]:
    document: dict[str, Any] = {
        "schema_version": "1.0",
        "base_sha": repo.base,
        "candidate_sha": repo.candidate,
        "verdict": "APPROVED",
        "summary": "Resumo ficticio.",
        "findings": [],
        "limitations": [],
    }
    document.update(overrides)
    return document


def _ledger(
    tmp_path: Path, repo: ReviewRepo, *, policy: ExecutionPolicy | None = None, base: str = ""
) -> Path:
    path = tmp_path / "ledger.jsonl"
    init_ledger(
        path,
        MissionHeader(
            mission_id="missao-ficticia",
            work_record="docs/work/2026-11-30-ficticio.md",
            repository=str(repo.path),
            base_sha=base or repo.base,
            authorization="Autorizacao ficticia.",
            prior_calls=0,
            policy=policy or ExecutionPolicy(),
            created_at="2026-11-30T10:00:00Z",
        ),
    )
    return path


def _request(repo: ReviewRepo, ledger: Path, fake: FakeCodex, **overrides: Any) -> ReviewRequest:
    values: dict[str, Any] = {
        "repo": repo.path,
        "ledger_path": ledger,
        "mission_id": "missao-ficticia",
        "base_sha": repo.base,
        "candidate_sha": repo.candidate,
        "handoff": HANDOFF,
        "policy": ExecutionPolicy(),
        "codex_bin": str(fake.executable),
    }
    values.update(overrides)
    return ReviewRequest(**values)


ENVIRON = {
    "PATH": "/usr/bin:/bin",
    "HOME": "/ficticio/home",
    "DATABASE_URL": "postgresql://ficticio",
    "OPENAI_API_KEY": "ficticio",
}


@pytest.fixture
def review(
    review_repo: ReviewRepo, fake_codex: FakeCodex, tmp_path: Path
) -> Callable[..., runner_module.ReviewOutcome]:
    ledger = _ledger(tmp_path, review_repo)

    def _run(**overrides: Any) -> runner_module.ReviewOutcome:
        return run_review(
            _request(review_repo, ledger, fake_codex, **overrides),
            environ=ENVIRON,
            run_root=tmp_path / "runs",
        )

    (tmp_path / "runs").mkdir()
    return _run


def _ledger_lines(tmp_path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in (tmp_path / "ledger.jsonl").read_text().splitlines()]


def test_accepted_review_runs_codex_isolated_and_records_the_call(
    review_repo: ReviewRepo,
    fake_codex: FakeCodex,
    review: Callable[..., runner_module.ReviewOutcome],
    tmp_path: Path,
) -> None:
    fake_codex.configure(response=_response(review_repo))
    before = worktree_snapshot(review_repo.path)

    outcome = review()

    assert outcome.status == "ACCEPTED", outcome.errors
    assert outcome.verdict == "APPROVED"
    assert outcome.call == 1
    assert outcome.exit_code == 0
    assert outcome.tokens == 1234
    assert worktree_snapshot(review_repo.path) == before
    sandbox, execution = fake_codex.records()
    assert sandbox["mode"] == "sandbox"
    run_dir = Path(outcome.run_dir or "")
    assert run_dir.parent == tmp_path / "runs"
    assert execution["cwd"] == os.path.realpath(run_dir / "repo")
    argv = execution["argv"]
    assert argv[:2] == ["--ask-for-approval", "never"]
    for flag in ("exec", "--ignore-user-config", "--ignore-rules", "--ephemeral"):
        assert flag in argv
    assert not any(token in argument for argument in argv for token in FORBIDDEN)
    assert argv[argv.index("--output-last-message") + 1] == str(run_dir / "response.json")
    assert "DATABASE_URL" not in execution["env"]
    assert "OPENAI_API_KEY" not in execution["env"]
    assert execution["env"]["HOME"] == "/ficticio/home"
    assert review_repo.candidate in argv[-1] and HANDOFF in argv[-1]
    assert not (run_dir / "repo" / "config" / "local").exists()
    assert PRIVATE_CONTENT not in json.dumps(execution)
    assert json.loads((run_dir / "outcome.json").read_text())["status"] == "ACCEPTED"
    reservation, result = _ledger_lines(tmp_path)[1:]
    assert reservation["candidate_sha"] == review_repo.candidate
    assert result["status"] == "ACCEPTED" and result["verdict"] == "APPROVED"


@pytest.mark.parametrize(
    ("behavior", "message"),
    [
        ({"response": None}, "empty"),
        ({"response": "{"}, "invalid JSON"),
        ({"stale": True}, "older than the run"),
    ],
)
def test_missing_invalid_or_stale_response_is_rejected(
    review_repo: ReviewRepo,
    fake_codex: FakeCodex,
    review: Callable[..., runner_module.ReviewOutcome],
    tmp_path: Path,
    behavior: dict[str, Any],
    message: str,
) -> None:
    fake_codex.configure(**{"response": _response(review_repo), **behavior})

    outcome = review()

    assert outcome.status == "RESPONSE_REJECTED"
    assert any(message in error for error in outcome.errors), outcome.errors
    assert _ledger_lines(tmp_path)[-1]["status"] == "RESPONSE_REJECTED"


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"candidate_sha": "f" * 40}, "candidate_sha"),
        ({"verdict": "CHANGES_REQUESTED"}, "CHANGES_REQUESTED without"),
        ({"extra": 1}, "unexpected field"),
    ],
)
def test_incoherent_or_mismatched_response_is_rejected_and_blocks_retry(
    review_repo: ReviewRepo,
    fake_codex: FakeCodex,
    review: Callable[..., runner_module.ReviewOutcome],
    overrides: dict[str, Any],
    message: str,
) -> None:
    fake_codex.configure(response=_response(review_repo, **overrides))

    outcome = review()
    retry = review()

    assert outcome.status == "RESPONSE_REJECTED"
    assert any(message in error for error in outcome.errors), outcome.errors
    assert retry.status == "LEDGER_REFUSED"
    assert len([r for r in fake_codex.records() if r["mode"] == "exec"]) == 1


def test_process_failure_is_reported_without_retry(
    review_repo: ReviewRepo,
    fake_codex: FakeCodex,
    review: Callable[..., runner_module.ReviewOutcome],
) -> None:
    fake_codex.configure(response=_response(review_repo), exit_code=1, stderr="auth failed\n")

    outcome = review()

    assert outcome.status == "PROCESS_FAILED"
    assert outcome.exit_code == 1
    assert len([r for r in fake_codex.records() if r["mode"] == "exec"]) == 1


def test_timeout_is_reported_and_recorded(
    review_repo: ReviewRepo,
    fake_codex: FakeCodex,
    review: Callable[..., runner_module.ReviewOutcome],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_run_process(*args: Any, **kwargs: Any) -> ProcessResult:
        return ProcessResult(exit_code=None, timed_out=True, duration_s=180.0, started_ns=0)

    monkeypatch.setattr(runner_module, "run_process", fake_run_process)

    outcome = review()

    assert outcome.status == "TIMEOUT"
    assert _ledger_lines(tmp_path)[-1]["status"] == "TIMEOUT"


def test_executor_worktree_change_interrupts(
    review_repo: ReviewRepo,
    fake_codex: FakeCodex,
    review: Callable[..., runner_module.ReviewOutcome],
) -> None:
    fake_codex.configure(response=_response(review_repo), touch=str(review_repo.path / "README.md"))

    outcome = review()

    assert outcome.status == "WORKTREE_CHANGED"


def test_clone_change_interrupts(
    review_repo: ReviewRepo,
    fake_codex: FakeCodex,
    review: Callable[..., runner_module.ReviewOutcome],
) -> None:
    fake_codex.configure(response=_response(review_repo), touch_cwd="README.md")

    outcome = review()

    assert outcome.status == "CLONE_CHANGED"


def test_failed_preflight_refuses_before_any_reservation(
    review_repo: ReviewRepo,
    fake_codex: FakeCodex,
    review: Callable[..., runner_module.ReviewOutcome],
    tmp_path: Path,
) -> None:
    fake_codex.configure(response=_response(review_repo), preflight=["READ_CLONE allow"])

    outcome = review()

    assert outcome.status == "SANDBOX_REFUSED"
    assert [r["mode"] for r in fake_codex.records()] == ["sandbox"]
    assert len(_ledger_lines(tmp_path)) == 1


def test_invalid_context_refuses_before_codex(
    review_repo: ReviewRepo,
    fake_codex: FakeCodex,
    review: Callable[..., runner_module.ReviewOutcome],
) -> None:
    (review_repo.path / "README.md").write_text("alterado\n")

    outcome = review()

    assert outcome.status == "CONTEXT_REFUSED"
    assert fake_codex.records() == []


def test_missing_ledger_refuses_before_codex(
    review_repo: ReviewRepo, fake_codex: FakeCodex, tmp_path: Path
) -> None:
    outcome = run_review(
        _request(review_repo, tmp_path / "inexistente.jsonl", fake_codex), environ=ENVIRON
    )

    assert outcome.status == "LEDGER_REFUSED"
    assert fake_codex.records() == []


def test_base_outside_the_mission_is_refused(
    review_repo: ReviewRepo, fake_codex: FakeCodex, tmp_path: Path
) -> None:
    ledger = _ledger(tmp_path, review_repo, base=review_repo.candidate)

    outcome = run_review(_request(review_repo, ledger, fake_codex), environ=ENVIRON)

    assert outcome.status == "LEDGER_REFUSED"
    assert "mission base" in outcome.errors[0]


def test_call_limit_is_enforced_across_invocations(
    review_repo: ReviewRepo, fake_codex: FakeCodex, tmp_path: Path
) -> None:
    policy = ExecutionPolicy(max_calls=1)
    ledger = _ledger(tmp_path, review_repo, policy=policy)
    fake_codex.configure(response=_response(review_repo))
    runs = tmp_path / "runs"
    runs.mkdir()

    first = run_review(
        _request(review_repo, ledger, fake_codex, policy=policy), environ=ENVIRON, run_root=runs
    )
    second = run_review(
        _request(review_repo, ledger, fake_codex, policy=policy), environ=ENVIRON, run_root=runs
    )

    assert first.status == "ACCEPTED"
    assert second.status == "LEDGER_REFUSED" and "call limit" in second.errors[0]


@pytest.mark.parametrize(
    "overrides",
    [{"model": "modelo; rm -rf"}, {"reasoning_effort": "ultra"}, {"focus": "x" * 2001}],
)
def test_invalid_request_is_refused_before_codex(
    review: Callable[..., runner_module.ReviewOutcome],
    fake_codex: FakeCodex,
    overrides: dict[str, Any],
) -> None:
    outcome = review(**overrides)

    assert outcome.status == "REQUEST_REFUSED"
    assert fake_codex.records() == []


def test_interrupted_call_keeps_the_reservation_blocking(
    review_repo: ReviewRepo,
    fake_codex: FakeCodex,
    review: Callable[..., runner_module.ReviewOutcome],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def interrupted(*args: Any, **kwargs: Any) -> ProcessResult:
        raise KeyboardInterrupt

    monkeypatch.setattr(runner_module, "run_process", interrupted)

    with pytest.raises(KeyboardInterrupt):
        review()

    lines = _ledger_lines(tmp_path)
    assert lines[-1]["type"] == "result" and lines[-1]["status"] == "PROCESS_FAILED"
    with open_ledger(tmp_path / "ledger.jsonl") as ledger:
        assert ledger.consumed_calls == 1


def test_build_exec_argv_never_uses_shell_or_permissive_modes(tmp_path: Path) -> None:
    argv = build_exec_argv(
        codex_bin="codex",
        clone=tmp_path / "repo",
        home=tmp_path / "home",
        schema_path=tmp_path / "schema.json",
        output_path=tmp_path / "response.json",
        prompt="Revisao ficticia.",
        model="modelo-ficticio",
        reasoning_effort="high",
    )

    assert argv[0] == "codex"
    assert argv[argv.index("--model") + 1] == "modelo-ficticio"
    assert 'model_reasoning_effort="high"' in argv
    assert 'default_permissions="codex-review"' in argv
    assert not any(token in argument for argument in argv for token in FORBIDDEN)
    assert argv[-1] == "Revisao ficticia."


def test_prompt_is_lean_and_names_the_exact_range() -> None:
    prompt = build_prompt(
        base_sha="a" * 40, candidate_sha="b" * 40, handoff=HANDOFF, focus="Foco ficticio."
    )

    assert "a" * 40 in prompt and "b" * 40 in prompt
    assert HANDOFF in prompt and "Foco ficticio." in prompt
    assert len(prompt) < 3000
    assert not prompt.startswith("-")


@pytest.mark.parametrize(
    ("stderr", "expected"),
    [
        ("x\ntokens used\n26.039\n", 26039),
        ("tokens used\n1,234\n", 1234),
        ("tokens used\n12\n", 12),
        ("sem consumo\n", None),
    ],
)
def test_parse_tokens(stderr: str, expected: int | None) -> None:
    assert parse_tokens(stderr) == expected


def _child_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def _wait_dead(pid: int) -> bool:
    for _ in range(50):
        if not _child_alive(pid):
            return True
        time.sleep(0.1)
    return False


def _script(tmp_path: Path, body: str) -> list[str]:
    script = tmp_path / "process.py"
    script.write_text(body)
    return [sys.executable, str(script)]


CHILD = (
    "import subprocess, sys, time\n"
    "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
    "open(sys.argv[1] if len(sys.argv) > 1 else {pid!r}, 'w').write(str(child.pid))\n"
    "time.sleep({sleep})\n"
)


def test_run_process_timeout_kills_the_process_group(tmp_path: Path) -> None:
    pid_file = tmp_path / "child.pid"
    argv = _script(tmp_path, CHILD.format(pid=str(pid_file), sleep=30))

    result = run_process(
        argv,
        cwd=tmp_path,
        env={"PATH": "/usr/bin:/bin"},
        stdout_path=tmp_path / "out.log",
        stderr_path=tmp_path / "err.log",
        timeout_s=2,
        kill_grace_s=1,
    )

    assert result.timed_out and result.exit_code is None
    assert _wait_dead(int(pid_file.read_text()))


def test_run_process_cleans_up_children_left_after_exit(tmp_path: Path) -> None:
    pid_file = tmp_path / "child.pid"
    argv = _script(tmp_path, CHILD.format(pid=str(pid_file), sleep=0))

    result = run_process(
        argv,
        cwd=tmp_path,
        env={"PATH": "/usr/bin:/bin"},
        stdout_path=tmp_path / "out.log",
        stderr_path=tmp_path / "err.log",
        timeout_s=30,
        kill_grace_s=1,
    )

    assert result.exit_code == 0 and not result.timed_out
    assert _wait_dead(int(pid_file.read_text()))


def test_response_file_never_created_is_rejected(
    review_repo: ReviewRepo,
    fake_codex: FakeCodex,
    review: Callable[..., runner_module.ReviewOutcome],
) -> None:
    fake_codex.configure(no_create=True)

    outcome = review()

    assert outcome.status == "RESPONSE_REJECTED"
    assert "was not created" in outcome.errors[0]


def test_non_utf8_response_is_rejected_without_traceback(
    review_repo: ReviewRepo,
    fake_codex: FakeCodex,
    review: Callable[..., runner_module.ReviewOutcome],
    tmp_path: Path,
) -> None:
    fake_codex.configure(response_hex="7b22ff22fe7d")

    outcome = review()

    assert outcome.status == "RESPONSE_REJECTED"
    assert "UTF-8" in outcome.errors[0]
    assert _ledger_lines(tmp_path)[-1]["status"] == "RESPONSE_REJECTED"


def test_preexisting_response_is_refused_before_any_reservation(
    review_repo: ReviewRepo,
    fake_codex: FakeCodex,
    review: Callable[..., runner_module.ReviewOutcome],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    real_prepare = runner_module._prepare_run

    def prepare_with_stale_response(*args: Any, **kwargs: Any) -> Path:
        run_dir = real_prepare(*args, **kwargs)
        (run_dir / "response.json").write_text(json.dumps(_response(review_repo)))
        return run_dir

    monkeypatch.setattr(runner_module, "_prepare_run", prepare_with_stale_response)

    outcome = review()

    assert outcome.status == "SANDBOX_REFUSED"
    assert "stale response" in outcome.errors[0]
    assert [r["mode"] for r in fake_codex.records()] == ["sandbox"]
    assert len(_ledger_lines(tmp_path)) == 1


def test_ledger_inside_the_repository_is_refused_before_opening(
    review_repo: ReviewRepo, fake_codex: FakeCodex
) -> None:
    ledger = review_repo.path / "config" / "local" / "ledger.jsonl"

    outcome = run_review(_request(review_repo, ledger, fake_codex), environ=ENVIRON)

    assert outcome.status == "LEDGER_REFUSED"
    assert "outside the repository" in outcome.errors[0]
    assert not ledger.exists()
    assert fake_codex.records() == []

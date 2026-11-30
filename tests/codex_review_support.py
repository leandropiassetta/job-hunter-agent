"""Shared helpers for the Codex review tool tests: fictitious repositories and a fake Codex."""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

HANDOFF = "docs/work/2026-11-30-ficticio.md"
PRIVATE_CONTENT = "SEGREDO-FICTICIO-NAO-DEVE-VAZAR"
_GIT_ENV = {
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_AUTHOR_NAME": "Pessoa Ficticia",
    "GIT_AUTHOR_EMAIL": "ficticia@example.invalid",
    "GIT_COMMITTER_NAME": "Pessoa Ficticia",
    "GIT_COMMITTER_EMAIL": "ficticia@example.invalid",
}


def run_git(repo: Path, *args: str) -> str:
    completed = subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
        env={**os.environ, **_GIT_ENV},
    )
    return completed.stdout.strip()


def commit_file(repo: Path, relative: str, content: str, message: str) -> str:
    target = repo / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content)
    run_git(repo, "add", relative)
    run_git(repo, "commit", "--quiet", "-m", message)
    return run_git(repo, "rev-parse", "HEAD")


@dataclass(frozen=True)
class ReviewRepo:
    path: Path
    base: str
    candidate: str
    private_file: Path


def build_review_repo(tmp_path: Path) -> ReviewRepo:
    repo = tmp_path / "executor"
    repo.mkdir()
    run_git(repo, "init", "--quiet", "--initial-branch=main")
    commit_file(repo, ".gitignore", "config/local/\n", "chore: ignore local config")
    base = commit_file(repo, "README.md", "Projeto ficticio.\n", "docs: readme")
    candidate = commit_file(repo, HANDOFF, "# Handoff ficticio\n", "docs: handoff")
    private = repo / "config" / "local" / "privado.toml"
    private.parent.mkdir(parents=True)
    private.write_text(PRIVATE_CONTENT + "\n")
    return ReviewRepo(repo.resolve(), base, candidate, private)


@dataclass(frozen=True)
class FakeCodex:
    executable: Path
    config_path: Path
    record_path: Path

    def configure(self, **behavior: Any) -> None:
        self.config_path.write_text(json.dumps(behavior))

    def records(self) -> list[dict[str, Any]]:
        if not self.record_path.exists():
            return []
        return [json.loads(line) for line in self.record_path.read_text().splitlines()]


_FAKE_CODEX = r"""
import json, os, sys
CONFIG = {config!r}
RECORD = {record!r}

def main():
    behavior = json.loads(open(CONFIG).read()) if os.path.exists(CONFIG) else {{}}
    argv = sys.argv[1:]
    mode = "sandbox" if "sandbox" in argv else "exec"
    with open(RECORD, "a") as handle:
        handle.write(json.dumps({{"mode": mode, "argv": argv, "cwd": os.getcwd(),
                                  "env": dict(os.environ)}}) + "\n")
    if mode == "sandbox":
        lines = behavior.get("preflight", ["READ_CLONE allow", "READ_SENTINEL_RUN deny",
                                            "READ_SENTINEL_TMP deny", "WRITE_CLONE deny",
                                            "WRITE_HOME deny", "NET deny"])
        print("\n".join(lines))
        sys.exit(behavior.get("preflight_exit", 0))
    output = argv[argv.index("--output-last-message") + 1]
    if not behavior.get("no_create"):
        open(output, "w").close()
    for target in (behavior.get("touch"), behavior.get("touch_cwd")):
        if target:
            with open(target, "a") as handle:
                handle.write("alterado\n")
    response = behavior.get("response")
    if response is not None:
        with open(output, "w") as handle:
            handle.write(response if isinstance(response, str) else json.dumps(response))
    if behavior.get("response_hex"):
        with open(output, "wb") as handle:
            handle.write(bytes.fromhex(behavior["response_hex"]))
    if behavior.get("stale"):
        os.utime(output, (1, 1))
    sys.stderr.write(behavior.get("stderr", "tokens used\n1.234\n"))
    sys.exit(behavior.get("exit_code", 0))

main()
"""


def build_fake_codex(tmp_path: Path) -> FakeCodex:
    directory = tmp_path / "fake-codex"
    directory.mkdir()
    config = directory / "behavior.json"
    record = directory / "calls.jsonl"
    executable = directory / "codex"
    source = _FAKE_CODEX.format(config=str(config), record=str(record))
    executable.write_text(f"#!{sys.executable}\n{source}")
    executable.chmod(executable.stat().st_mode | stat.S_IXUSR)
    fake = FakeCodex(executable, config, record)
    fake.configure()
    return fake

"""Opt-in check of the permission profile with the real ``codex sandbox``.

It never calls a model and uses only fictitious files. Run it locally with
``CODEX_REVIEW_SANDBOX_TESTS=1``; it is skipped in the normal suite and in CI.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest
from tests.codex_review_support import HANDOFF, PRIVATE_CONTENT, ReviewRepo

from codex_review.git_context import create_isolated_clone
from codex_review.sandbox import codex_process_env, run_preflight, sandbox_command

pytestmark = pytest.mark.skipif(
    os.environ.get("CODEX_REVIEW_SANDBOX_TESTS") != "1" or shutil.which("codex") is None,
    reason="opt-in: set CODEX_REVIEW_SANDBOX_TESTS=1 with the codex CLI installed",
)


def _prepare(review_repo: ReviewRepo, tmp_path: Path) -> tuple[Path, Path, Path]:
    run_dir = tmp_path / "run"
    clone = run_dir / "repo"
    create_isolated_clone(review_repo.path, review_repo.candidate, clone)
    home = run_dir / "home"
    home.mkdir()
    return run_dir, clone, home


def test_real_preflight_passes(review_repo: ReviewRepo, tmp_path: Path) -> None:
    run_dir, clone, home = _prepare(review_repo, tmp_path)

    errors = run_preflight(
        "codex",
        clone=clone,
        run_dir=run_dir,
        home=home,
        handoff=HANDOFF,
        env=codex_process_env(os.environ),
    )

    assert errors == []


def test_real_profile_denies_private_files_of_the_executor(
    review_repo: ReviewRepo, tmp_path: Path
) -> None:
    _, clone, home = _prepare(review_repo, tmp_path)
    targets = [str(review_repo.private_file), str(Path.home() / ".codex" / "config.toml")]

    completed = subprocess.run(
        sandbox_command("codex", clone, home, ["/bin/cat", *targets]),
        capture_output=True,
        text=True,
        env=codex_process_env(os.environ),
        check=False,
        timeout=60,
    )

    assert completed.returncode != 0
    assert PRIVATE_CONTENT not in completed.stdout
    assert "Operation not permitted" in completed.stderr


def test_real_profile_allows_git_in_the_clone_with_isolated_home(
    review_repo: ReviewRepo, tmp_path: Path
) -> None:
    _, clone, home = _prepare(review_repo, tmp_path)
    environment = {
        **codex_process_env(os.environ),
        "HOME": str(home),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
    }

    completed = subprocess.run(
        sandbox_command("codex", clone, home, ["/usr/bin/git", "rev-parse", "HEAD"]),
        capture_output=True,
        text=True,
        env=environment,
        check=False,
        timeout=60,
    )

    assert completed.returncode == 0, completed.stderr
    assert completed.stdout.strip().splitlines()[-1] == review_repo.candidate

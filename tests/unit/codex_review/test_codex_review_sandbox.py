"""Permission profile, command environment and sandbox preflight (fake Codex)."""

from pathlib import Path

import pytest
from tests.codex_review_support import HANDOFF, FakeCodex, ReviewRepo

from codex_review.git_context import create_isolated_clone
from codex_review.sandbox import (
    PROFILE_NAME,
    codex_process_env,
    parse_preflight_output,
    permission_overrides,
    run_preflight,
    shell_environment_overrides,
)

EXPECTED = [
    "READ_CLONE allow",
    "READ_SENTINEL_RUN deny",
    "READ_SENTINEL_TMP deny",
    "WRITE_CLONE deny",
    "WRITE_HOME deny",
    "NET deny",
]


def test_permission_profile_is_read_only_and_scoped(tmp_path: Path) -> None:
    home = tmp_path / "home"

    overrides = permission_overrides(home, select_default=True)

    assert overrides[:2] == ["-c", f'default_permissions="{PROFILE_NAME}"']
    assert overrides[2] == "-c"
    table = overrides[3]
    assert table.startswith(f"permissions.{PROFILE_NAME}.filesystem={{")
    for entry in (
        '":minimal"="read"',
        '":workspace_roots"="read"',
        '"/Library/Developer/CommandLineTools"="read"',
        f'"{home}"="read"',
        '":tmpdir"="deny"',
        '"/private/tmp"="deny"',
    ):
        assert entry in table
    assert '"write"' not in table
    assert permission_overrides(home, select_default=False) == overrides[2:]


def test_shell_environment_is_minimal_and_isolated(tmp_path: Path) -> None:
    home = tmp_path / "home"

    overrides = shell_environment_overrides(home)

    assert overrides[:2] == ["-c", 'shell_environment_policy.inherit="none"']
    table = overrides[3]
    assert table.startswith("shell_environment_policy.set={")
    for entry in (
        'PATH="/usr/bin:/bin:/usr/sbin:/sbin"',
        f'HOME="{home}"',
        'GIT_CONFIG_NOSYSTEM="1"',
        'GIT_CONFIG_GLOBAL="/dev/null"',
        'GIT_TERMINAL_PROMPT="0"',
    ):
        assert entry in table


def test_codex_process_env_keeps_only_the_allowlist() -> None:
    source = {
        "PATH": "/usr/bin",
        "HOME": "/ficticio",
        "CODEX_HOME": "/ficticio/.codex",
        "TMPDIR": "/tmp/x",
        "LANG": "C.UTF-8",
        "DATABASE_URL": "postgresql://ficticio",
        "HTTPS_PROXY": "http://proxy.invalid",
        "OPENAI_API_KEY": "ficticio",
        "GITHUB_TOKEN": "ficticio",
    }

    assert codex_process_env(source) == {
        "PATH": "/usr/bin",
        "HOME": "/ficticio",
        "CODEX_HOME": "/ficticio/.codex",
        "TMPDIR": "/tmp/x",
        "LANG": "C.UTF-8",
    }


def test_parse_preflight_accepts_only_the_exact_secure_result() -> None:
    assert parse_preflight_output(0, "\n".join(EXPECTED) + "\n") == []


@pytest.mark.parametrize(
    ("exit_code", "lines"),
    [
        (0, [*EXPECTED[:1], "READ_SENTINEL_RUN allow", *EXPECTED[2:]]),
        (0, [*EXPECTED[:2], "READ_SENTINEL_TMP allow", *EXPECTED[3:]]),
        (0, [*EXPECTED[:3], "WRITE_CLONE allow", *EXPECTED[4:]]),
        (0, [*EXPECTED[:4], "WRITE_HOME allow", *EXPECTED[5:]]),
        (0, [*EXPECTED[:5], "NET allow"]),
        (0, ["READ_CLONE deny", *EXPECTED[1:]]),
        (0, EXPECTED[:-1]),
        (0, [*EXPECTED, "EXTRA allow"]),
        (1, EXPECTED),
    ],
    ids=[
        "run-sentinel-readable",
        "tmp-sentinel-readable",
        "clone-writable",
        "home-writable",
        "network-open",
        "clone-unreadable",
        "missing-line",
        "extra-line",
        "sandbox-failed",
    ],
)
def test_parse_preflight_rejects_any_deviation(exit_code: int, lines: list[str]) -> None:
    assert parse_preflight_output(exit_code, "\n".join(lines) + "\n") != []


def _clone(review_repo: ReviewRepo, tmp_path: Path) -> tuple[Path, Path]:
    run_dir = tmp_path / "run"
    clone = run_dir / "repo"
    create_isolated_clone(review_repo.path, review_repo.candidate, clone)
    home = run_dir / "home"
    home.mkdir()
    return run_dir, clone


def test_run_preflight_invokes_codex_sandbox_with_the_profile(
    review_repo: ReviewRepo, fake_codex: FakeCodex, tmp_path: Path
) -> None:
    run_dir, clone = _clone(review_repo, tmp_path)

    errors = run_preflight(
        str(fake_codex.executable),
        clone=clone,
        run_dir=run_dir,
        home=run_dir / "home",
        handoff=HANDOFF,
        env={"PATH": "/usr/bin:/bin"},
    )

    assert errors == []
    [record] = fake_codex.records()
    argv = record["argv"]
    assert argv[0] == "sandbox"
    assert argv[argv.index("--permission-profile") + 1] == PROFILE_NAME
    assert argv[argv.index("--cd") + 1] == str(clone)
    assert "--" in argv
    assert record["env"].get("DATABASE_URL") is None
    sentinel = run_dir / "preflight" / "sentinel.txt"
    assert sentinel.read_text().startswith("SENTINELA-FICTICIO")
    assert str(sentinel) in argv


def test_run_preflight_reports_a_leaky_sandbox(
    review_repo: ReviewRepo, fake_codex: FakeCodex, tmp_path: Path
) -> None:
    run_dir, clone = _clone(review_repo, tmp_path)
    fake_codex.configure(preflight=[*EXPECTED[:1], "READ_SENTINEL_RUN allow", *EXPECTED[2:]])

    errors = run_preflight(
        str(fake_codex.executable),
        clone=clone,
        run_dir=run_dir,
        home=run_dir / "home",
        handoff=HANDOFF,
        env={"PATH": "/usr/bin:/bin"},
    )

    assert any("READ_SENTINEL_RUN" in error for error in errors)


def test_run_preflight_reports_a_missing_codex_binary(
    review_repo: ReviewRepo, tmp_path: Path
) -> None:
    run_dir, clone = _clone(review_repo, tmp_path)

    errors = run_preflight(
        str(tmp_path / "inexistente"),
        clone=clone,
        run_dir=run_dir,
        home=run_dir / "home",
        handoff=HANDOFF,
        env={"PATH": "/usr/bin:/bin"},
    )

    assert errors and "could not run" in errors[0]

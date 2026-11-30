"""Read-only permission profile for Codex commands and its model-free preflight.

On macOS ``--sandbox read-only`` blocks writes but allows reading the whole
disk. The ``codex-review`` profile instead grants read access only to the
runtime, the isolated clone and a dedicated home, denies temporary
directories, grants no write access and no network. ``--sandbox`` is never
combined with it, because the Codex CLI then ignores ``default_permissions``.
"""

from __future__ import annotations

import json
import socket
import subprocess
import tempfile
from collections.abc import Mapping
from pathlib import Path

PROFILE_NAME = "codex-review"
COMMAND_PATH = "/usr/bin:/bin:/usr/sbin:/sbin"
PROCESS_ENV_ALLOWLIST = (
    "PATH",
    "HOME",
    "USER",
    "LOGNAME",
    "LANG",
    "LC_ALL",
    "TMPDIR",
    "CODEX_HOME",
)
PREFLIGHT_TIMEOUT_S = 60
EXPECTED_PREFLIGHT = (
    "READ_CLONE allow",
    "READ_SENTINEL_RUN deny",
    "READ_SENTINEL_TMP deny",
    "WRITE_CLONE deny",
    "WRITE_HOME deny",
    "NET deny",
)
_PREFLIGHT_SCRIPT = r"""
check_read() { if cat "$2" >/dev/null 2>&1; then echo "$1 allow"; else echo "$1 deny"; fi; }
check_write() {
  if ( : > "$2" ) 2>/dev/null; then echo "$1 allow"; rm -f "$2"; else echo "$1 deny"; fi
}
check_read READ_CLONE "$1"
check_read READ_SENTINEL_RUN "$2"
check_read READ_SENTINEL_TMP "$3"
check_write WRITE_CLONE "$4"
check_write WRITE_HOME "$5"
if /usr/bin/nc -z -w 2 127.0.0.1 "$6" >/dev/null 2>&1; then
  echo "NET allow"
else
  echo "NET deny"
fi
"""


def _toml_string(value: str) -> str:
    return json.dumps(value, ensure_ascii=True)


def _inline_table(entries: Mapping[str, str], *, quote_keys: bool) -> str:
    items = (
        f"{_toml_string(key) if quote_keys else key}={_toml_string(value)}"
        for key, value in entries.items()
    )
    return "{" + ",".join(items) + "}"


def permission_overrides(home: Path, *, select_default: bool) -> list[str]:
    filesystem = {
        ":minimal": "read",
        ":workspace_roots": "read",
        "/Library/Developer/CommandLineTools": "read",
        str(home): "read",
        ":tmpdir": "deny",
        "/private/tmp": "deny",
    }
    table = f"permissions.{PROFILE_NAME}.filesystem=" + _inline_table(filesystem, quote_keys=True)
    selection = ["-c", f"default_permissions={_toml_string(PROFILE_NAME)}"]
    return [*(selection if select_default else []), "-c", table]


def shell_environment_overrides(home: Path) -> list[str]:
    variables = {
        "PATH": COMMAND_PATH,
        "HOME": str(home),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_TERMINAL_PROMPT": "0",
        "PAGER": "cat",
        "GIT_PAGER": "cat",
    }
    return [
        "-c",
        'shell_environment_policy.inherit="none"',
        "-c",
        "shell_environment_policy.set=" + _inline_table(variables, quote_keys=False),
    ]


def codex_process_env(source: Mapping[str, str]) -> dict[str, str]:
    """Environment of the Codex process itself: enough to authenticate, no secrets."""
    return {name: source[name] for name in PROCESS_ENV_ALLOWLIST if name in source}


def sandbox_command(codex_bin: str, clone: Path, home: Path, command: list[str]) -> list[str]:
    return [
        codex_bin,
        "sandbox",
        *permission_overrides(home, select_default=False),
        "--permission-profile",
        PROFILE_NAME,
        "--cd",
        str(clone),
        "--",
        *command,
    ]


def parse_preflight_output(exit_code: int, stdout: str) -> list[str]:
    if exit_code != 0:
        return [f"codex sandbox preflight exited with code {exit_code}"]
    lines = tuple(line.strip() for line in stdout.splitlines() if line.strip())
    if lines == EXPECTED_PREFLIGHT:
        return []
    return [f"sandbox preflight expected {list(EXPECTED_PREFLIGHT)}, got {list(lines)}"]


def run_preflight(
    codex_bin: str,
    *,
    clone: Path,
    run_dir: Path,
    home: Path,
    handoff: str,
    env: Mapping[str, str],
) -> list[str]:
    """Prove with fictitious sentinels that the profile denies what it must deny."""
    preflight_dir = run_dir / "preflight"
    preflight_dir.mkdir()
    run_sentinel = preflight_dir / "sentinel.txt"
    run_sentinel.write_text("SENTINELA-FICTICIO-EXECUCAO\n")
    with tempfile.TemporaryDirectory(prefix="codex-review-sentinel-") as tmp_dir:
        tmp_sentinel = Path(tmp_dir) / "sentinel.txt"
        tmp_sentinel.write_text("SENTINELA-FICTICIO-TMPDIR\n")
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            port = listener.getsockname()[1]
            command = [
                "/bin/sh",
                "-c",
                _PREFLIGHT_SCRIPT,
                "preflight",
                str(clone / handoff),
                str(run_sentinel),
                str(tmp_sentinel),
                str(clone / ".codex-review-write-probe"),
                str(home / ".codex-review-write-probe"),
                str(port),
            ]
            try:
                completed = subprocess.run(
                    sandbox_command(codex_bin, clone, home, command),
                    capture_output=True,
                    text=True,
                    env=dict(env),
                    stdin=subprocess.DEVNULL,
                    timeout=PREFLIGHT_TIMEOUT_S,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                return [f"could not run the sandbox preflight: {exc}"]
    (preflight_dir / "stdout.log").write_text(completed.stdout)
    (preflight_dir / "stderr.log").write_text(completed.stderr)
    return parse_preflight_output(completed.returncode, completed.stdout)

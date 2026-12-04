"""deploy/requirements.lock is the single source of production versions.

The image installs only the lock; CI and development install the lock together
with the project and its development tools in one resolution. These tests fail
when the environment that runs the quality gates diverges from the lock or when
pyproject.toml and the lock describe different production closures.
"""

from __future__ import annotations

from importlib import metadata
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import NormalizedName, canonicalize_name

_LOCK = Path(__file__).resolve().parents[2] / "deploy" / "requirements.lock"
_PROJECT = "job-hunter-agent"


def _locked_versions() -> dict[NormalizedName, str]:
    pins: dict[NormalizedName, str] = {}
    # Requirement-file options (hashes, indexes, markers) are rejected so that
    # every line is a plain exact pin.
    for raw in _LOCK.read_text(encoding="ascii").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        name, separator, version = line.partition("==")
        assert separator and version and not any(c in line for c in ";[ @"), (
            f"lock entries must be exact unconditional pins: {line}"
        )
        key = canonicalize_name(name)
        assert key not in pins, f"duplicate lock entry: {line}"
        pins[key] = version
    return pins


def _production_closure() -> set[NormalizedName]:
    """Installed distributions required by the project without its extras."""
    closure: set[NormalizedName] = set()
    visited: set[tuple[NormalizedName, frozenset[str]]] = set()
    pending: list[tuple[str, frozenset[str]]] = [(_PROJECT, frozenset())]
    while pending:
        name, extras = pending.pop()
        key = canonicalize_name(name)
        if (key, extras) in visited:
            continue
        visited.add((key, extras))
        if key != canonicalize_name(_PROJECT):
            closure.add(key)
        for entry in metadata.requires(name) or []:
            requirement = Requirement(entry)
            environments = [{"extra": extra} for extra in ("", *sorted(extras))]
            if requirement.marker is None or any(
                requirement.marker.evaluate(environment) for environment in environments
            ):
                pending.append((requirement.name, frozenset(requirement.extras)))
    return closure


def test_lock_is_exactly_the_production_closure_of_pyproject() -> None:
    locked = set(_locked_versions())
    closure = _production_closure()
    assert closure - locked == set(), "production dependencies missing from the lock"
    assert locked - closure == set(), "lock entries no longer required by pyproject.toml"


def _installed_version(name: str) -> str | None:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def test_installed_production_versions_match_the_lock() -> None:
    installed = {name: _installed_version(name) for name in _locked_versions()}
    mismatches = {
        name: (version, installed[name])
        for name, version in _locked_versions().items()
        if installed[name] != version
    }
    assert mismatches == {}, "installed versions differ from deploy/requirements.lock"

"""Git checks for the review context, the isolated clone and integrity snapshots."""

from __future__ import annotations

import hashlib
import os
import subprocess
from pathlib import Path, PurePosixPath

from codex_review.contract import SHA_PATTERN

_SAFE_GIT = ("git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false")


class ContextRefused(Exception):
    """The repository state does not allow a trustworthy review."""


def _run(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    completed = subprocess.run(
        [*_SAFE_GIT, *args],
        cwd=repo,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
    )
    if check and completed.returncode != 0:
        raise ContextRefused(f"git {' '.join(args)} failed: {completed.stderr.strip()}")
    return completed


def git(repo: Path, *args: str) -> str:
    return _run(repo, *args).stdout.strip()


def repository_root(path: Path) -> Path:
    return Path(os.path.realpath(git(path, "rev-parse", "--show-toplevel")))


def require_commit(repo: Path, name: str, sha: str) -> None:
    if not SHA_PATTERN.match(sha):
        raise ContextRefused(f"{name} must be a full lowercase 40-hex SHA, got {sha!r}")
    completed = _run(repo, "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}", check=False)
    if completed.returncode != 0 or completed.stdout.strip() != sha:
        raise ContextRefused(f"{name} {sha} does not exist as a commit")


def is_ancestor_or_equal(repo: Path, ancestor: str, descendant: str) -> bool:
    completed = _run(repo, "merge-base", "--is-ancestor", ancestor, descendant, check=False)
    if completed.returncode not in (0, 1):
        raise ContextRefused(f"cannot compare {ancestor} and {descendant}")
    return completed.returncode == 0


def _validate_handoff(handoff: str) -> None:
    path = PurePosixPath(handoff)
    if not handoff or path.is_absolute() or ".." in path.parts:
        raise ContextRefused(f"handoff must be a relative path inside the repository: {handoff!r}")


def verify_review_context(repo: Path, *, base_sha: str, candidate_sha: str, handoff: str) -> None:
    """Refuse any state in which Codex would not review exactly the candidate."""
    require_commit(repo, "base_sha", base_sha)
    require_commit(repo, "candidate_sha", candidate_sha)
    if base_sha == candidate_sha or not is_ancestor_or_equal(repo, base_sha, candidate_sha):
        raise ContextRefused("base_sha must be a strict ancestor of candidate_sha")
    head = git(repo, "rev-parse", "HEAD")
    if head != candidate_sha:
        raise ContextRefused(f"HEAD {head} differs from candidate_sha {candidate_sha}")
    if git(repo, "status", "--porcelain=v1", "--untracked-files=all"):
        raise ContextRefused("executor worktree is not clean (tracked or untracked changes)")
    _validate_handoff(handoff)
    if _run(repo, "cat-file", "-e", f"{candidate_sha}:{handoff}", check=False).returncode != 0:
        raise ContextRefused(f"handoff {handoff!r} does not exist in the candidate")
    if git(repo, "ls-tree", "--name-only", candidate_sha, "--", ".codex"):
        raise ContextRefused("candidate contains a project .codex/ configuration")


def _ignored_fingerprint(repo: Path) -> str:
    """Hash metadata of every ignored file, never their contents.

    Size, mtime, ctime, inode and mode detect ordinary writes, including a
    same-size overwrite with restored mtime. This is a complementary guard, not
    an absolute integrity guarantee: content is deliberately not read.
    """
    listing = subprocess.run(
        [*_SAFE_GIT, "ls-files", "--others", "--ignored", "--exclude-standard", "-z"],
        cwd=repo,
        capture_output=True,
        stdin=subprocess.DEVNULL,
    )
    if listing.returncode != 0:
        raise ContextRefused("git ls-files for ignored files failed")
    digest = hashlib.sha256()
    for relative in sorted(item for item in listing.stdout.split(b"\0") if item):
        try:
            status = os.lstat(repo / os.fsdecode(relative))
            facts = (
                f"{status.st_size}:{status.st_mtime_ns}:{status.st_ctime_ns}:"
                f"{status.st_ino}:{status.st_mode}"
            )
        except FileNotFoundError:
            facts = "missing"
        digest.update(relative + b"\0" + facts.encode() + b"\n")
    return digest.hexdigest()


def _local_config_fingerprint(repo: Path) -> str:
    completed = _run(repo, "config", "--local", "--list", "-z", check=False)
    return hashlib.sha256(completed.stdout.encode()).hexdigest()


def worktree_snapshot(repo: Path) -> str:
    """Capture HEAD, status, ignored-file metadata, refs, stash and local config."""
    return "\n--\n".join(
        [
            git(repo, "rev-parse", "HEAD"),
            git(repo, "status", "--porcelain=v1", "--ignored", "--untracked-files=all"),
            _ignored_fingerprint(repo),
            git(repo, "for-each-ref", "--format=%(refname) %(objectname)"),
            git(repo, "stash", "list"),
            _local_config_fingerprint(repo),
        ]
    )


def create_isolated_clone(repo: Path, candidate_sha: str, destination: Path) -> None:
    """Clone the executor repository locally, check out the candidate, drop the remote."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    git(repo, "clone", "--quiet", "--no-checkout", str(repo), str(destination))
    git(destination, "checkout", "--quiet", "--detach", candidate_sha)
    git(destination, "remote", "remove", "origin")
    if git(destination, "rev-parse", "HEAD") != candidate_sha:
        raise ContextRefused("isolated clone is not at the candidate")
    if git(destination, "remote") or git(destination, "status", "--porcelain", "--ignored"):
        raise ContextRefused("isolated clone is not clean or still has a remote")


def clone_state(clone: Path) -> str:
    return "\n--\n".join(
        [
            git(clone, "rev-parse", "HEAD"),
            git(clone, "status", "--porcelain=v1", "--ignored", "--untracked-files=all"),
            git(clone, "for-each-ref", "--format=%(refname) %(objectname)"),
            git(clone, "remote", "-v"),
            _local_config_fingerprint(clone),
        ]
    )

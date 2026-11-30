"""Review context checks, isolated clone and worktree snapshots."""

import os
from collections.abc import Callable
from pathlib import Path

import pytest
from tests.codex_review_support import HANDOFF, PRIVATE_CONTENT, ReviewRepo, commit_file

from codex_review.git_context import (
    ContextRefused,
    clone_state,
    create_isolated_clone,
    is_ancestor_or_equal,
    repository_root,
    verify_review_context,
    worktree_snapshot,
)


def _verify(repo: ReviewRepo, **overrides: str) -> None:
    arguments = {"base_sha": repo.base, "candidate_sha": repo.candidate, "handoff": HANDOFF}
    arguments.update(overrides)
    verify_review_context(repo.path, **arguments)


def test_accepts_a_clean_worktree_at_the_candidate_with_ignored_files(
    review_repo: ReviewRepo,
) -> None:
    assert review_repo.private_file.exists()

    _verify(review_repo)


def test_repository_root_is_canonical(review_repo: ReviewRepo) -> None:
    assert repository_root(review_repo.path / "docs") == review_repo.path


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("base_sha", "abc1234", "full"),
        ("candidate_sha", "B" * 40, "full"),
        ("base_sha", "0" * 40, "does not exist"),
        ("handoff", "/etc/hosts", "handoff"),
        ("handoff", "docs/../README.md", "handoff"),
        ("handoff", "docs/work/inexistente.md", "handoff"),
    ],
)
def test_refuses_invalid_arguments(
    review_repo: ReviewRepo, field: str, value: str, message: str
) -> None:
    with pytest.raises(ContextRefused, match=message):
        _verify(review_repo, **{field: value})


def test_refuses_equal_base_and_candidate(review_repo: ReviewRepo) -> None:
    with pytest.raises(ContextRefused, match="strict ancestor"):
        _verify(review_repo, base_sha=review_repo.candidate)


def test_refuses_base_that_is_not_an_ancestor(review_repo: ReviewRepo) -> None:
    with pytest.raises(ContextRefused, match="strict ancestor"):
        _verify(review_repo, base_sha=review_repo.candidate, candidate_sha=review_repo.base)


def test_refuses_head_different_from_candidate(
    review_repo: ReviewRepo, git: Callable[..., str]
) -> None:
    git(review_repo.path, "checkout", "--quiet", "--detach", review_repo.base)

    with pytest.raises(ContextRefused, match="HEAD"):
        _verify(review_repo)


def test_refuses_tracked_changes(review_repo: ReviewRepo) -> None:
    (review_repo.path / "README.md").write_text("alterado\n")

    with pytest.raises(ContextRefused, match="not clean"):
        _verify(review_repo)


def test_refuses_untracked_files(review_repo: ReviewRepo) -> None:
    (review_repo.path / "novo.txt").write_text("novo\n")

    with pytest.raises(ContextRefused, match="not clean"):
        _verify(review_repo)


def test_refuses_project_codex_configuration_in_the_candidate(review_repo: ReviewRepo) -> None:
    candidate = commit_file(
        review_repo.path, ".codex/config.toml", 'model = "ficticio"\n', "chore: codex"
    )

    with pytest.raises(ContextRefused, match=r"\.codex"):
        _verify(review_repo, candidate_sha=candidate)


def test_is_ancestor_or_equal(review_repo: ReviewRepo) -> None:
    assert is_ancestor_or_equal(review_repo.path, review_repo.base, review_repo.candidate)
    assert is_ancestor_or_equal(review_repo.path, review_repo.base, review_repo.base)
    assert not is_ancestor_or_equal(review_repo.path, review_repo.candidate, review_repo.base)


def test_snapshot_detects_tracked_ignored_and_ref_changes(
    review_repo: ReviewRepo, git: Callable[..., str]
) -> None:
    original = worktree_snapshot(review_repo.path)
    assert worktree_snapshot(review_repo.path) == original

    (review_repo.path / "config" / "local" / "outro.toml").write_text("x\n")
    with_ignored = worktree_snapshot(review_repo.path)
    assert with_ignored != original

    git(review_repo.path, "branch", "ramo-ficticio")
    assert worktree_snapshot(review_repo.path) != with_ignored


def test_isolated_clone_has_only_the_candidate_without_remote_or_ignored_files(
    review_repo: ReviewRepo, tmp_path: Path, git: Callable[..., str]
) -> None:
    clone = tmp_path / "run" / "repo"

    create_isolated_clone(review_repo.path, review_repo.candidate, clone)

    assert git(clone, "rev-parse", "HEAD") == review_repo.candidate
    assert git(clone, "remote") == ""
    assert git(clone, "status", "--porcelain", "--ignored") == ""
    assert not (clone / "config" / "local").exists()
    assert git(clone, "cat-file", "-t", review_repo.base) == "commit"
    assert clone_state(clone).startswith(review_repo.candidate)


def test_clone_state_detects_changes(review_repo: ReviewRepo, tmp_path: Path) -> None:
    clone = tmp_path / "run" / "repo"
    create_isolated_clone(review_repo.path, review_repo.candidate, clone)
    original = clone_state(clone)

    (clone / "README.md").write_text("alterado\n")

    assert clone_state(clone) != original


def test_snapshot_detects_content_change_of_an_existing_ignored_file(
    review_repo: ReviewRepo,
) -> None:
    original = worktree_snapshot(review_repo.path)
    stat = review_repo.private_file.stat()

    review_repo.private_file.write_text("CONTEUDO-FICTICIO-ALTERADO\n")
    os.utime(review_repo.private_file, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000))

    assert worktree_snapshot(review_repo.path) != original


def test_snapshot_does_not_expose_ignored_contents(review_repo: ReviewRepo) -> None:
    assert PRIVATE_CONTENT not in worktree_snapshot(review_repo.path)


@pytest.mark.parametrize(
    "change",
    [
        ("branch", "ramo-ficticio"),
        ("remote", "add", "origem", "/caminho/ficticio"),
        ("config", "--local", "ficticio.chave", "valor"),
    ],
    ids=["ref", "remote", "config"],
)
def test_clone_state_detects_git_metadata_changes(
    review_repo: ReviewRepo, tmp_path: Path, git: Callable[..., str], change: tuple[str, ...]
) -> None:
    clone = tmp_path / "run" / "repo"
    create_isolated_clone(review_repo.path, review_repo.candidate, clone)
    original = clone_state(clone)

    git(clone, *change)

    assert git(clone, "status", "--porcelain") == ""
    assert clone_state(clone) != original


def test_snapshot_detects_same_size_overwrite_with_restored_times(
    review_repo: ReviewRepo,
) -> None:
    original_stat = review_repo.private_file.stat()
    original = worktree_snapshot(review_repo.path)
    replacement = "X" * original_stat.st_size

    review_repo.private_file.write_text(replacement)
    os.utime(review_repo.private_file, ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns))

    restored = review_repo.private_file.stat()
    assert (restored.st_size, restored.st_mtime_ns) == (
        original_stat.st_size,
        original_stat.st_mtime_ns,
    )
    assert worktree_snapshot(review_repo.path) != original

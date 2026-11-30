"""Fixtures for the Codex review tool tests."""

from collections.abc import Callable
from pathlib import Path

import pytest
from tests.codex_review_support import (
    FakeCodex,
    ReviewRepo,
    build_fake_codex,
    build_review_repo,
    run_git,
)


@pytest.fixture
def review_repo(tmp_path: Path) -> ReviewRepo:
    return build_review_repo(tmp_path)


@pytest.fixture
def fake_codex(tmp_path: Path) -> FakeCodex:
    return build_fake_codex(tmp_path)


@pytest.fixture
def git() -> Callable[..., str]:
    return run_git

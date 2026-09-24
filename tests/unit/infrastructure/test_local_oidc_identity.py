"""Tests for private local OIDC subject input."""

from pathlib import Path

import pytest

from job_hunter.infrastructure.local_oidc_identity import (
    LocalOidcSubjectError,
    load_local_oidc_subject,
)


def test_local_oidc_subject_is_loaded_without_normalizing_identity(tmp_path: Path) -> None:
    path = tmp_path / "subject.txt"
    path.write_text("fictitious-provider-subject\n", encoding="utf-8")

    result = load_local_oidc_subject(path, allowed_root=tmp_path)

    assert result == "fictitious-provider-subject"


def test_local_oidc_subject_cannot_escape_allowed_root(tmp_path: Path) -> None:
    allowed_root = tmp_path / "allowed"
    allowed_root.mkdir()
    outside = tmp_path / "subject.txt"
    outside.write_text("fictitious-provider-subject", encoding="utf-8")

    with pytest.raises(LocalOidcSubjectError, match="allowed root"):
        load_local_oidc_subject(outside, allowed_root=allowed_root)


@pytest.mark.parametrize("payload", ["", " subject", "subject ", "first\nsecond\n"])
def test_local_oidc_subject_requires_exactly_one_value(
    tmp_path: Path,
    payload: str,
) -> None:
    path = tmp_path / "subject.txt"
    path.write_text(payload, encoding="utf-8")

    with pytest.raises(LocalOidcSubjectError, match="exactly one"):
        load_local_oidc_subject(path, allowed_root=tmp_path)

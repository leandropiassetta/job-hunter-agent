"""Safe local Profile import adapter tests."""

from datetime import datetime
from pathlib import Path
from uuid import UUID

import pytest

from job_hunter.application.profile import AddResumeVersionCommand
from job_hunter.domain.models import Location
from job_hunter.infrastructure.local_profile_import import (
    EmptyProfileImportError,
    InvalidProfileDocumentError,
    InvalidProfileEncodingError,
    ProfileImportFileNotFoundError,
    ProfileImportFileTooLargeError,
    UnsafeProfilePathError,
    UnsupportedProfileFormatError,
    build_local_profile_import,
    build_local_text_resume_import,
)


def _build_text_command(
    path: Path,
    *,
    allowed_root: Path,
    reference_time: datetime,
    profile_user_id: UUID,
) -> AddResumeVersionCommand:
    return build_local_text_resume_import(
        path,
        allowed_root=allowed_root,
        user_id=profile_user_id,
        candidate_name="Pessoa Ficticia",
        location=Location(
            country_code="BR",
            state_code="EX",
            city="Cidade Exemplo",
        ),
        recorded_at=reference_time,
    )


def test_text_resume_import_normalizes_content_and_preserves_artifact_hash(
    tmp_path: Path,
    reference_time: datetime,
    profile_user_id: UUID,
) -> None:
    path = tmp_path / "resume.txt"
    path.write_bytes(b"Resumo ficticio\r\n\r\nExperiencia ficticia.\r\n")

    command = _build_text_command(
        path,
        allowed_root=tmp_path,
        reference_time=reference_time,
        profile_user_id=profile_user_id,
    )

    assert command.user_id == profile_user_id
    assert command.content.normalized_text == "Resumo ficticio\n\nExperiencia ficticia."
    assert command.source.reference == "resume.txt"
    assert command.source.artifact_sha256 is not None
    assert command.source.artifact_sha256 != command.source.content_sha256


def test_text_resume_import_rejects_missing_file(
    tmp_path: Path,
    reference_time: datetime,
    profile_user_id: UUID,
) -> None:
    with pytest.raises(ProfileImportFileNotFoundError, match="not found"):
        _build_text_command(
            tmp_path / "missing.txt",
            allowed_root=tmp_path,
            reference_time=reference_time,
            profile_user_id=profile_user_id,
        )


def test_text_resume_import_rejects_empty_file(
    tmp_path: Path,
    reference_time: datetime,
    profile_user_id: UUID,
) -> None:
    path = tmp_path / "empty.txt"
    path.write_text(" \n\t", encoding="utf-8")

    with pytest.raises(EmptyProfileImportError, match="empty"):
        _build_text_command(
            path,
            allowed_root=tmp_path,
            reference_time=reference_time,
            profile_user_id=profile_user_id,
        )


def test_text_resume_import_rejects_unsupported_format(
    tmp_path: Path,
    reference_time: datetime,
    profile_user_id: UUID,
) -> None:
    path = tmp_path / "resume.pdf"
    path.write_bytes(b"%PDF-fictitious")

    with pytest.raises(UnsupportedProfileFormatError, match=r"\.txt"):
        _build_text_command(
            path,
            allowed_root=tmp_path,
            reference_time=reference_time,
            profile_user_id=profile_user_id,
        )


def test_text_resume_import_rejects_path_outside_allowed_root(
    tmp_path: Path,
    reference_time: datetime,
    profile_user_id: UUID,
) -> None:
    allowed_root = tmp_path / "allowed"
    allowed_root.mkdir()
    path = tmp_path / "outside.txt"
    path.write_text("Conteudo ficticio", encoding="utf-8")

    with pytest.raises(UnsafeProfilePathError, match="configured root"):
        _build_text_command(
            path,
            allowed_root=allowed_root,
            reference_time=reference_time,
            profile_user_id=profile_user_id,
        )


def test_text_resume_import_rejects_non_utf8_content(
    tmp_path: Path,
    reference_time: datetime,
    profile_user_id: UUID,
) -> None:
    path = tmp_path / "resume.txt"
    path.write_bytes(b"\xff\xfe")

    with pytest.raises(InvalidProfileEncodingError, match="UTF-8"):
        _build_text_command(
            path,
            allowed_root=tmp_path,
            reference_time=reference_time,
            profile_user_id=profile_user_id,
        )


def test_text_resume_import_rejects_oversized_content_before_full_read(
    tmp_path: Path,
    reference_time: datetime,
    profile_user_id: UUID,
) -> None:
    path = tmp_path / "resume.txt"
    path.write_bytes(b"x" * (2 * 1024 * 1024 + 1))

    with pytest.raises(ProfileImportFileTooLargeError, match="size limit"):
        _build_text_command(
            path,
            allowed_root=tmp_path,
            reference_time=reference_time,
            profile_user_id=profile_user_id,
        )


def test_structured_profile_import_wraps_invalid_document(
    tmp_path: Path,
    reference_time: datetime,
) -> None:
    path = tmp_path / "profile.toml"
    path.write_text("not valid toml = [", encoding="utf-8")

    with pytest.raises(InvalidProfileDocumentError, match="invalid"):
        build_local_profile_import(
            path,
            allowed_root=tmp_path,
            recorded_at=reference_time,
        )

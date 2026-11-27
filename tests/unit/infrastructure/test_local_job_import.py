"""Safe local manual job adapter tests."""

from datetime import datetime
from pathlib import Path

import pytest

from job_hunter.infrastructure.local_job_import import (
    EmptyLocalJobError,
    InvalidLocalJobDocumentError,
    LocalJobFileNotFoundError,
    LocalJobFileTooLargeError,
    UnsafeLocalJobPathError,
    UnsupportedLocalJobFormatError,
    build_local_manual_job_import,
    build_manual_job_import_from_toml,
)


def test_example_manual_job_document_builds_traceable_private_command(
    reference_time: datetime,
) -> None:
    command = build_local_manual_job_import(
        Path("config/manual_job_import.example.toml"),
        allowed_root=Path("config"),
        recorded_at=reference_time,
    )

    assert command.idempotency_key == "fictional-job-001"
    assert command.source_reference == "manual_job_import.example.toml"
    assert command.artifact_sha256 is not None
    assert command.content.company == "Empresa Ficticia"


@pytest.mark.parametrize(
    ("filename", "content", "error_type", "message"),
    [
        ("job.txt", b"fictitious", UnsupportedLocalJobFormatError, r"\.toml"),
        ("empty.toml", b" \n", EmptyLocalJobError, "empty"),
        ("invalid.toml", b"not valid = [", InvalidLocalJobDocumentError, "invalid"),
    ],
)
def test_local_manual_job_rejects_invalid_inputs(
    tmp_path: Path,
    reference_time: datetime,
    filename: str,
    content: bytes,
    error_type: type[Exception],
    message: str,
) -> None:
    path = tmp_path / filename
    path.write_bytes(content)

    with pytest.raises(error_type, match=message):
        build_local_manual_job_import(
            path,
            allowed_root=tmp_path,
            recorded_at=reference_time,
        )


def test_local_manual_job_rejects_missing_outside_and_oversized_files(
    tmp_path: Path,
    reference_time: datetime,
) -> None:
    with pytest.raises(LocalJobFileNotFoundError, match="not found"):
        build_local_manual_job_import(
            tmp_path / "missing.toml",
            allowed_root=tmp_path,
            recorded_at=reference_time,
        )

    allowed_root = tmp_path / "allowed"
    allowed_root.mkdir()
    outside = tmp_path / "outside.toml"
    outside.write_text("schema_version = 1", encoding="utf-8")
    with pytest.raises(UnsafeLocalJobPathError, match="configured root"):
        build_local_manual_job_import(
            outside,
            allowed_root=allowed_root,
            recorded_at=reference_time,
        )

    oversized = allowed_root / "oversized.toml"
    oversized.write_bytes(b"x" * (2 * 1024 * 1024 + 1))
    with pytest.raises(LocalJobFileTooLargeError, match="size limit"):
        build_local_manual_job_import(
            oversized,
            allowed_root=allowed_root,
            recorded_at=reference_time,
        )


def test_manual_job_toml_accepts_state_code(reference_time: datetime) -> None:
    command = build_manual_job_import_from_toml(
        Path("config/manual_job_import.example.toml").read_bytes(),
        source_reference="manual_job_import.example.toml",
        recorded_at=reference_time,
    )

    assert command.content.state_code == "EX"

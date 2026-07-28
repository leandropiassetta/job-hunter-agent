"""Safe local-file adapter for private manual job imports."""

import hashlib
import tomllib
from pathlib import Path

from pydantic import AwareDatetime, ValidationError

from job_hunter.application.catalog import ImportManualJobCommand
from job_hunter.application.catalog_errors import CatalogError
from job_hunter.config.loader import parse_local_manual_job_document

MAX_LOCAL_JOB_BYTES = 2 * 1024 * 1024


class LocalJobImportError(CatalogError):
    """Base error for local manual job file reads."""


class LocalJobFileNotFoundError(LocalJobImportError):
    """Raised when a local manual job document does not exist."""


class EmptyLocalJobError(LocalJobImportError):
    """Raised when a local manual job document is empty."""


class UnsupportedLocalJobFormatError(LocalJobImportError):
    """Raised when a local manual job document is not TOML."""


class UnsafeLocalJobPathError(LocalJobImportError):
    """Raised when a local manual job document escapes its allowed root."""


class InvalidLocalJobDocumentError(LocalJobImportError):
    """Raised when a local manual job document fails parsing or validation."""


class LocalJobReadError(LocalJobImportError):
    """Raised when an allowed local manual job document cannot be read."""


class LocalJobFileTooLargeError(LocalJobImportError):
    """Raised when a local manual job document exceeds its size limit."""


def build_local_manual_job_import(
    path: Path,
    *,
    allowed_root: Path,
    recorded_at: AwareDatetime,
) -> ImportManualJobCommand:
    if path.suffix.casefold() != ".toml":
        raise UnsupportedLocalJobFormatError("local manual job adapter only supports .toml files")

    root = allowed_root.resolve()
    candidate = path.resolve()
    try:
        reference = candidate.relative_to(root).as_posix()
    except ValueError as error:
        raise UnsafeLocalJobPathError(
            "local manual job file must remain inside the configured root"
        ) from error

    try:
        with candidate.open("rb") as source:
            raw_document = source.read(MAX_LOCAL_JOB_BYTES + 1)
    except FileNotFoundError as error:
        raise LocalJobFileNotFoundError("local manual job file was not found") from error
    except OSError as error:
        raise LocalJobReadError("local manual job file could not be read") from error

    if len(raw_document) > MAX_LOCAL_JOB_BYTES:
        raise LocalJobFileTooLargeError("local manual job file exceeds the size limit")
    if not raw_document or not raw_document.strip():
        raise EmptyLocalJobError("local manual job file is empty")

    return build_manual_job_import_from_toml(
        raw_document,
        source_reference=reference,
        recorded_at=recorded_at,
    )


def build_manual_job_import_from_toml(
    raw_document: bytes,
    *,
    source_reference: str,
    recorded_at: AwareDatetime,
) -> ImportManualJobCommand:
    """Build a private manual import from bounded bytes supplied by an adapter."""
    if len(raw_document) > MAX_LOCAL_JOB_BYTES:
        raise LocalJobFileTooLargeError("local manual job file exceeds the size limit")
    if not raw_document or not raw_document.strip():
        raise EmptyLocalJobError("local manual job file is empty")
    if not source_reference.strip():
        raise InvalidLocalJobDocumentError("local manual job source reference is empty")
    try:
        document = parse_local_manual_job_document(raw_document)
    except (UnicodeDecodeError, tomllib.TOMLDecodeError, ValidationError) as error:
        raise InvalidLocalJobDocumentError("local manual job document is invalid") from error

    return ImportManualJobCommand(
        user_id=document.user_id,
        idempotency_key=document.idempotency_key,
        recorded_at=recorded_at,
        original_url=document.original_url,
        source_published_at=document.source_published_at,
        source_reference=source_reference,
        artifact_sha256=hashlib.sha256(raw_document).hexdigest(),
        content=document.job,
    )

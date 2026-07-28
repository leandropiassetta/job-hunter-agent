"""Safe local-file adapters for versioned Profile use cases."""

import hashlib
import json
import tomllib
from pathlib import Path
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ValidationError

from job_hunter.application.profile import (
    AddResumeVersionCommand,
    ImportProfileCommand,
)
from job_hunter.application.profile_errors import ProfileError
from job_hunter.config.loader import parse_local_profile_document
from job_hunter.domain.enums import ProfileSourceKind
from job_hunter.domain.models import Location
from job_hunter.domain.profile import ProfileSource, ResumeContent

MAX_LOCAL_PROFILE_BYTES = 2 * 1024 * 1024


class LocalProfileImportError(ProfileError):
    """Base error for safe local profile file reads."""


class ProfileImportFileNotFoundError(LocalProfileImportError):
    """Raised when the requested local profile file does not exist."""


class EmptyProfileImportError(LocalProfileImportError):
    """Raised when a local profile file has no meaningful content."""


class UnsupportedProfileFormatError(LocalProfileImportError):
    """Raised when a local profile adapter does not support the file extension."""


class UnsafeProfilePathError(LocalProfileImportError):
    """Raised when a local profile file escapes its configured root."""


class InvalidProfileEncodingError(LocalProfileImportError):
    """Raised when a text profile is not valid UTF-8."""


class InvalidProfileDocumentError(LocalProfileImportError):
    """Raised when a structured local profile does not match its schema."""


class ProfileImportReadError(LocalProfileImportError):
    """Raised when an allowed local profile file cannot be read."""


class ProfileImportFileTooLargeError(LocalProfileImportError):
    """Raised when a local profile file exceeds the deterministic size limit."""


def _sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _model_sha256(model: BaseModel) -> str:
    canonical = json.dumps(
        model.model_dump(mode="json"),
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode()
    return _sha256(canonical)


def _read_allowed_file(
    path: Path,
    *,
    allowed_root: Path,
    supported_suffix: str,
) -> tuple[bytes, str]:
    if path.suffix.casefold() != supported_suffix:
        raise UnsupportedProfileFormatError(
            f"local profile adapter only supports {supported_suffix} files"
        )

    root = allowed_root.resolve()
    candidate = path.resolve()
    try:
        reference = candidate.relative_to(root).as_posix()
    except ValueError as error:
        raise UnsafeProfilePathError(
            "local profile file must remain inside the configured root"
        ) from error

    try:
        with candidate.open("rb") as source:
            content = source.read(MAX_LOCAL_PROFILE_BYTES + 1)
    except FileNotFoundError as error:
        raise ProfileImportFileNotFoundError("local profile file was not found") from error
    except OSError as error:
        raise ProfileImportReadError("local profile file could not be read") from error

    if len(content) > MAX_LOCAL_PROFILE_BYTES:
        raise ProfileImportFileTooLargeError("local profile file exceeds the size limit")
    if not content or not content.strip():
        raise EmptyProfileImportError("local profile file is empty")
    return content, reference


def build_local_profile_import(
    path: Path,
    *,
    allowed_root: Path,
    recorded_at: AwareDatetime,
    actor: str = "local-profile-import",
) -> ImportProfileCommand:
    raw_document, reference = _read_allowed_file(
        path,
        allowed_root=allowed_root,
        supported_suffix=".toml",
    )
    return build_profile_import_from_toml(
        raw_document,
        source_reference=reference,
        recorded_at=recorded_at,
        actor=actor,
    )


def build_profile_import_from_toml(
    raw_document: bytes,
    *,
    source_reference: str,
    recorded_at: AwareDatetime,
    actor: str = "local-profile-import",
) -> ImportProfileCommand:
    """Build a Profile command from bounded bytes supplied by a trusted adapter."""
    if len(raw_document) > MAX_LOCAL_PROFILE_BYTES:
        raise ProfileImportFileTooLargeError("local profile file exceeds the size limit")
    if not raw_document or not raw_document.strip():
        raise EmptyProfileImportError("local profile file is empty")
    if not source_reference.strip():
        raise InvalidProfileDocumentError("profile source reference is empty")
    try:
        document = parse_local_profile_document(raw_document)
    except (UnicodeDecodeError, tomllib.TOMLDecodeError, ValidationError) as error:
        raise InvalidProfileDocumentError("local profile document is invalid") from error
    artifact_sha256 = _sha256(raw_document)
    return ImportProfileCommand(
        user_id=document.user_id,
        user_display_name=document.user_display_name,
        recorded_at=recorded_at,
        actor=actor,
        resume_source=ProfileSource(
            kind=ProfileSourceKind.LOCAL_FILE,
            reference=source_reference,
            content_sha256=_model_sha256(document.resume),
            artifact_sha256=artifact_sha256,
        ),
        resume=document.resume,
        preference_source=ProfileSource(
            kind=ProfileSourceKind.LOCAL_FILE,
            reference=source_reference,
            content_sha256=_model_sha256(document.preferences),
            artifact_sha256=artifact_sha256,
        ),
        preferences=document.preferences,
    )


def build_local_text_resume_import(
    path: Path,
    *,
    allowed_root: Path,
    user_id: UUID,
    candidate_name: str,
    location: Location,
    recorded_at: AwareDatetime,
    actor: str = "local-text-resume-import",
) -> AddResumeVersionCommand:
    raw_document, reference = _read_allowed_file(
        path,
        allowed_root=allowed_root,
        supported_suffix=".txt",
    )
    try:
        text = raw_document.decode("utf-8")
    except UnicodeDecodeError as error:
        raise InvalidProfileEncodingError("text resume must use UTF-8 encoding") from error

    normalized_text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized_text:
        raise EmptyProfileImportError("text resume has no meaningful content")
    content = ResumeContent(
        candidate_name=candidate_name,
        location=location,
        normalized_text=normalized_text,
    )
    return AddResumeVersionCommand(
        user_id=user_id,
        recorded_at=recorded_at,
        actor=actor,
        source=ProfileSource(
            kind=ProfileSourceKind.LOCAL_FILE,
            reference=reference,
            content_sha256=_model_sha256(content),
            artifact_sha256=_sha256(raw_document),
        ),
        content=content,
    )

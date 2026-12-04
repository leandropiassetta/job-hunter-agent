"""Build Profile and Catalog commands from dashboard JSON payloads."""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
from typing import Any
from uuid import UUID

from pydantic import AwareDatetime, BaseModel

from job_hunter.api.schemas import DashboardJobRequest, DashboardProfileRequest
from job_hunter.application.catalog import ImportManualJobCommand
from job_hunter.application.profile import ImportProfileCommand
from job_hunter.domain.enums import ProfileSourceKind
from job_hunter.domain.profile import ProfileSource
from job_hunter.infrastructure.resume_document import (
    RefusalCode,
    ResumeDocumentRefusedError,
)

DASHBOARD_PROFILE_SOURCE = "dashboard-form"
DASHBOARD_JOB_SOURCE = "dashboard-paste"


def _canonical_sha256(value: Any) -> str:
    canonical = json.dumps(
        value,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode()
    return hashlib.sha256(canonical).hexdigest()


def _model_sha256(model: BaseModel) -> str:
    return _canonical_sha256(model.model_dump(mode="json"))


def pasted_job_idempotency_key(user_id: UUID, request: DashboardJobRequest) -> str:
    """Identify a pasted job by its owner, URL and validated canonical content.

    The content is hashed after model validation, so key order, explicit
    defaults and normalized duplicates do not create new identities, while any
    change to the URL or to the content creates a new private posting.
    """
    digest = _canonical_sha256(
        {
            "user_id": str(user_id),
            "original_url": str(request.original_url) if request.original_url else None,
            "content": request.job.model_dump(mode="json"),
        }
    )
    return f"pasted-{digest}"


def build_dashboard_job_command(
    user_id: UUID,
    request: DashboardJobRequest,
    *,
    recorded_at: AwareDatetime,
) -> ImportManualJobCommand:
    return ImportManualJobCommand(
        user_id=user_id,
        idempotency_key=pasted_job_idempotency_key(user_id, request),
        recorded_at=recorded_at,
        original_url=request.original_url,
        source_reference=DASHBOARD_JOB_SOURCE,
        content=request.job,
    )


def build_dashboard_profile_command(
    user_id: UUID,
    request: DashboardProfileRequest,
    *,
    existing_display_name: str | None,
    recorded_at: AwareDatetime,
    actor: str,
) -> ImportProfileCommand:
    """Build a profile import whose display name never overrides an existing user."""
    display_name = existing_display_name or request.display_name or request.resume.candidate_name
    return ImportProfileCommand(
        user_id=user_id,
        user_display_name=display_name,
        recorded_at=recorded_at,
        actor=actor,
        resume_source=ProfileSource(
            kind=ProfileSourceKind.MANUAL_ENTRY,
            reference=DASHBOARD_PROFILE_SOURCE,
            content_sha256=_model_sha256(request.resume),
        ),
        resume=request.resume,
        preference_source=ProfileSource(
            kind=ProfileSourceKind.MANUAL_ENTRY,
            reference=DASHBOARD_PROFILE_SOURCE,
            content_sha256=_model_sha256(request.preferences),
        ),
        preferences=request.preferences,
    )


def decode_resume_document(content_base64: str) -> bytes:
    """Decode strict base64; invalid input is refused without echoing it."""
    try:
        return base64.b64decode(content_base64, validate=True)
    except (binascii.Error, ValueError):
        raise ResumeDocumentRefusedError(RefusalCode.INVALID_BASE64) from None

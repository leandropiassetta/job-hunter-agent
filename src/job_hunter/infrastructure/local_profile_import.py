"""Local-file adapter for the versioned profile import use case."""

import hashlib
import json
from pathlib import Path

from pydantic import AwareDatetime, BaseModel

from job_hunter.application.profile import ImportProfileCommand
from job_hunter.config.loader import load_local_profile_document
from job_hunter.domain.enums import ProfileSourceKind
from job_hunter.domain.profile import ProfileSource


def _model_sha256(model: BaseModel) -> str:
    canonical = json.dumps(
        model.model_dump(mode="json"),
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode()
    return hashlib.sha256(canonical).hexdigest()


def build_local_profile_import(
    path: Path,
    *,
    recorded_at: AwareDatetime,
    actor: str = "local-profile-import",
) -> ImportProfileCommand:
    document = load_local_profile_document(path)
    reference = path.name
    return ImportProfileCommand(
        user_id=document.user_id,
        recorded_at=recorded_at,
        actor=actor,
        resume_source=ProfileSource(
            kind=ProfileSourceKind.LOCAL_FILE,
            reference=reference,
            content_sha256=_model_sha256(document.resume),
        ),
        resume=document.resume,
        preference_source=ProfileSource(
            kind=ProfileSourceKind.LOCAL_FILE,
            reference=reference,
            content_sha256=_model_sha256(document.preferences),
        ),
        preferences=document.preferences,
    )

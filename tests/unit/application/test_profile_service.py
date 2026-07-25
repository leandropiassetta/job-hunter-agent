"""Versioned profile use-case tests."""

from datetime import datetime, timedelta
from uuid import UUID, uuid4

import pytest

from job_hunter.application.profile import (
    ImportProfileCommand,
    ProfileImportConflictError,
    ProfileNotFoundError,
    ProfileService,
)
from job_hunter.domain.enums import ProfileSourceKind
from job_hunter.domain.profile import PreferenceContent, ProfileSource, ResumeContent
from job_hunter.infrastructure.profile_memory_repository import InMemoryProfileRepository


def _source(digest: str) -> ProfileSource:
    return ProfileSource(
        kind=ProfileSourceKind.LOCAL_FILE,
        reference="profile.toml",
        content_sha256=digest,
    )


def _command(
    *,
    user_id: UUID,
    at: datetime,
    resume: ResumeContent,
    preferences: PreferenceContent,
    resume_digest: str = "a" * 64,
    preference_digest: str = "b" * 64,
) -> ImportProfileCommand:
    return ImportProfileCommand(
        user_id=user_id,
        recorded_at=at,
        actor="test-import",
        resume_source=_source(resume_digest),
        resume=resume,
        preference_source=_source(preference_digest),
        preferences=preferences,
    )


def test_first_import_creates_complete_versioned_profile(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
    preference_content: PreferenceContent,
) -> None:
    service = ProfileService(InMemoryProfileRepository())

    result = service.import_profile(
        _command(
            user_id=profile_user_id,
            at=reference_time,
            resume=resume_content,
            preferences=preference_content,
        )
    )
    snapshot = service.get_active_profile(profile_user_id)

    assert result.resume_created
    assert result.preference_created
    assert result.resume_version.version_number == 1
    assert result.preference_version.version_number == 1
    assert result.user.revision == 1
    assert snapshot.resume == result.resume_version
    assert snapshot.preferences == result.preference_version


def test_identical_import_is_idempotent(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
    preference_content: PreferenceContent,
) -> None:
    repository = InMemoryProfileRepository()
    service = ProfileService(repository)
    command = _command(
        user_id=profile_user_id,
        at=reference_time,
        resume=resume_content,
        preferences=preference_content,
    )
    first = service.import_profile(command)
    second = service.import_profile(
        command.model_copy(update={"recorded_at": reference_time + timedelta(minutes=1)})
    )

    assert not second.resume_created
    assert not second.preference_created
    assert second.user == first.user
    assert len(repository.list_resume_versions(profile_user_id)) == 1
    assert len(repository.list_preference_versions(profile_user_id)) == 1


def test_preference_change_does_not_duplicate_resume(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
    preference_content: PreferenceContent,
) -> None:
    repository = InMemoryProfileRepository()
    service = ProfileService(repository)
    service.import_profile(
        _command(
            user_id=profile_user_id,
            at=reference_time,
            resume=resume_content,
            preferences=preference_content,
        )
    )
    changed_preferences = preference_content.model_copy(update={"remote_brazil": False})

    result = service.import_profile(
        _command(
            user_id=profile_user_id,
            at=reference_time + timedelta(minutes=1),
            resume=resume_content,
            preferences=changed_preferences,
            preference_digest="c" * 64,
        )
    )

    assert not result.resume_created
    assert result.preference_created
    assert result.preference_version.version_number == 2
    assert result.user.revision == 2
    assert len(repository.list_resume_versions(profile_user_id)) == 1


def test_same_digest_with_different_content_is_rejected(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
    preference_content: PreferenceContent,
) -> None:
    service = ProfileService(InMemoryProfileRepository())
    command = _command(
        user_id=profile_user_id,
        at=reference_time,
        resume=resume_content,
        preferences=preference_content,
    )
    service.import_profile(command)
    conflicting_resume = resume_content.model_copy(
        update={"professional_summary": "Outro resumo ficticio."}
    )

    with pytest.raises(ProfileImportConflictError, match="same profile content hash"):
        service.import_profile(
            command.model_copy(
                update={
                    "recorded_at": reference_time + timedelta(minutes=1),
                    "resume": conflicting_resume,
                }
            )
        )


def test_missing_profile_is_explicit() -> None:
    service = ProfileService(InMemoryProfileRepository())

    with pytest.raises(ProfileNotFoundError):
        service.get_active_profile(uuid4())

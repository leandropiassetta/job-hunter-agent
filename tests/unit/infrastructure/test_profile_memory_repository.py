"""In-memory profile repository contract tests."""

from datetime import datetime, timedelta
from uuid import UUID, uuid4

import pytest

from job_hunter.application.profile_errors import (
    ProfileConcurrencyError,
    ProfileDuplicateError,
    ProfileReferenceError,
)
from job_hunter.domain.enums import ProfileSourceKind
from job_hunter.domain.profile import (
    PreferenceContent,
    PreferenceVersion,
    ProfileSource,
    ResumeContent,
    ResumeVersion,
    User,
)
from job_hunter.infrastructure.profile_memory_repository import InMemoryProfileRepository


def _source(digest: str) -> ProfileSource:
    return ProfileSource(
        kind=ProfileSourceKind.LOCAL_FILE,
        reference="profile.toml",
        content_sha256=digest,
    )


def _user(user_id: UUID, at: datetime) -> User:
    return User(
        user_id=user_id,
        display_name="Pessoa Ficticia",
        created_at=at,
        updated_at=at,
    )


def test_repository_enforces_version_ownership_and_sequence(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
) -> None:
    repository = InMemoryProfileRepository()
    first = ResumeVersion(
        user_id=profile_user_id,
        version_number=1,
        created_at=reference_time,
        created_by="test",
        source=_source("a" * 64),
        content=resume_content,
    )

    with pytest.raises(ProfileReferenceError, match="unknown user"):
        repository.save_resume_version(first)

    repository.save_user(_user(profile_user_id, reference_time))
    repository.save_resume_version(first)

    skipped = ResumeVersion(
        user_id=profile_user_id,
        version_number=3,
        created_at=reference_time,
        created_by="test",
        source=_source("b" * 64),
        content=resume_content,
    )
    with pytest.raises(ProfileConcurrencyError, match="sequential"):
        repository.save_resume_version(skipped)

    assert repository.get_resume_version(uuid4(), first.resume_version_id) is None


def test_repository_requires_valid_active_references_and_revision(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
    preference_content: PreferenceContent,
) -> None:
    repository = InMemoryProfileRepository()
    user = _user(profile_user_id, reference_time)
    repository.save_user(user)
    resume = ResumeVersion(
        user_id=profile_user_id,
        version_number=1,
        created_at=reference_time,
        created_by="test",
        source=_source("a" * 64),
        content=resume_content,
    )
    preferences = PreferenceVersion(
        user_id=profile_user_id,
        version_number=1,
        created_at=reference_time,
        created_by="test",
        source=_source("b" * 64),
        content=preference_content,
    )
    repository.save_resume_version(resume)
    repository.save_preference_version(preferences)

    active = user.activate_versions(
        updated_at=reference_time + timedelta(minutes=1),
        resume_version_id=resume.resume_version_id,
        preference_version_id=preferences.preference_version_id,
    )
    repository.save_user(active)

    stale_update = user.activate_versions(
        updated_at=reference_time + timedelta(minutes=2),
        resume_version_id=resume.resume_version_id,
    )
    with pytest.raises(ProfileConcurrencyError, match="revision"):
        repository.save_user(stale_update)

    regressive_timestamp = active.activate_versions(
        updated_at=reference_time,
    )
    with pytest.raises(ProfileConcurrencyError, match="cannot move backwards"):
        repository.save_user(regressive_timestamp)

    invalid_reference = active.activate_versions(
        updated_at=reference_time + timedelta(minutes=2),
        resume_version_id=uuid4(),
    )
    with pytest.raises(ProfileReferenceError, match="active resume"):
        repository.save_user(invalid_reference)


def test_repository_rejects_duplicate_version_identifiers_and_numbers(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
    preference_content: PreferenceContent,
) -> None:
    repository = InMemoryProfileRepository()
    repository.save_user(_user(profile_user_id, reference_time))
    first = ResumeVersion(
        user_id=profile_user_id,
        version_number=1,
        created_at=reference_time,
        created_by="test",
        source=_source("a" * 64),
        content=resume_content,
    )
    repository.save_resume_version(first)

    with pytest.raises(ProfileDuplicateError, match="identifier"):
        repository.save_resume_version(first)

    duplicate_number = ResumeVersion(
        user_id=profile_user_id,
        version_number=1,
        created_at=reference_time,
        created_by="test",
        source=_source("b" * 64),
        content=resume_content,
    )
    with pytest.raises(ProfileDuplicateError, match="number"):
        repository.save_resume_version(duplicate_number)

    preferences = PreferenceVersion(
        user_id=profile_user_id,
        version_number=1,
        created_at=reference_time,
        created_by="test",
        source=_source("c" * 64),
        content=preference_content,
    )
    repository.save_preference_version(preferences)

    with pytest.raises(ProfileDuplicateError, match="identifier"):
        repository.save_preference_version(preferences)

    duplicate_preference_number = PreferenceVersion(
        user_id=profile_user_id,
        version_number=1,
        created_at=reference_time,
        created_by="test",
        source=_source("d" * 64),
        content=preference_content,
    )
    with pytest.raises(ProfileDuplicateError, match="number"):
        repository.save_preference_version(duplicate_preference_number)


def test_repository_returns_deep_copies(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
) -> None:
    repository = InMemoryProfileRepository()
    repository.save_user(_user(profile_user_id, reference_time))
    version = ResumeVersion(
        user_id=profile_user_id,
        version_number=1,
        created_at=reference_time,
        created_by="test",
        source=_source("a" * 64),
        content=resume_content,
    )
    repository.save_resume_version(version)

    returned = repository.get_resume_version(profile_user_id, version.resume_version_id)
    assert returned is not None
    returned.content.location.city = "Outra Cidade Ficticia"

    stored = repository.get_resume_version(profile_user_id, version.resume_version_id)
    assert stored is not None
    assert stored.content.location.city == "Cidade Exemplo"

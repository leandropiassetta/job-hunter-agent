"""Transactional semantics of the in-memory Profile Unit of Work."""

from datetime import datetime, timedelta
from uuid import UUID

import pytest

from job_hunter.application.profile import (
    AddPreferenceVersionCommand,
    CreateUserCommand,
    ImportProfileCommand,
    ProfileService,
)
from job_hunter.application.profile_errors import ProfileImportConflictError
from job_hunter.domain.enums import ProfileSourceKind
from job_hunter.domain.profile import (
    PreferenceContent,
    ProfileSource,
    ResumeContent,
    User,
)
from job_hunter.infrastructure.profile_memory_uow import (
    InMemoryProfileUnitOfWorkFactory,
)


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


def test_in_memory_unit_of_work_publishes_only_committed_state(
    reference_time: datetime,
    profile_user_id: UUID,
) -> None:
    factory = InMemoryProfileUnitOfWorkFactory()

    with factory() as unit_of_work:
        unit_of_work.profiles.save_user(_user(profile_user_id, reference_time))

    assert factory.repository.get_user(profile_user_id) is None

    with factory() as unit_of_work:
        unit_of_work.profiles.save_user(_user(profile_user_id, reference_time))
        unit_of_work.commit()

    assert factory.repository.get_user(profile_user_id) is not None


def test_profile_import_rolls_back_resume_when_preferences_fail(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
    preference_content: PreferenceContent,
) -> None:
    factory = InMemoryProfileUnitOfWorkFactory()
    service = ProfileService(factory)
    service.create_user(
        CreateUserCommand(
            user_id=profile_user_id,
            display_name="Pessoa Ficticia",
            recorded_at=reference_time,
        )
    )
    service.add_preference_version(
        AddPreferenceVersionCommand(
            user_id=profile_user_id,
            recorded_at=reference_time,
            actor="test",
            source=_source("b" * 64),
            content=preference_content,
        )
    )
    user_before_failure = service.get_user(profile_user_id)
    conflicting_preferences = preference_content.model_copy(update={"remote_brazil": False})

    with pytest.raises(ProfileImportConflictError, match="preference content hash"):
        service.import_profile(
            ImportProfileCommand(
                user_id=profile_user_id,
                user_display_name="Pessoa Ficticia",
                recorded_at=reference_time + timedelta(minutes=1),
                actor="test",
                resume_source=_source("a" * 64),
                resume=resume_content,
                preference_source=_source("b" * 64),
                preferences=conflicting_preferences,
            )
        )

    assert service.get_user(profile_user_id) == user_before_failure
    assert service.list_resume_versions(profile_user_id) == []
    assert len(service.list_preference_versions(profile_user_id)) == 1

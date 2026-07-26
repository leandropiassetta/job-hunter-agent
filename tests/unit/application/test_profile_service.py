"""Versioned Profile use-case tests."""

from datetime import datetime, timedelta
from uuid import UUID, uuid4

import pytest

from job_hunter.application.profile import (
    AddPreferenceVersionCommand,
    AddResumeVersionCommand,
    CreateUserCommand,
    ImportProfileCommand,
    ProfileService,
)
from job_hunter.application.profile_errors import (
    IncompleteProfileError,
    ProfileConcurrencyError,
    ProfileDuplicateError,
    ProfileImportConflictError,
    ProfileNotFoundError,
)
from job_hunter.domain.enums import ProfileSourceKind
from job_hunter.domain.profile import PreferenceContent, ProfileSource, ResumeContent
from job_hunter.infrastructure.profile_memory_repository import InMemoryProfileRepository
from job_hunter.infrastructure.profile_memory_uow import (
    InMemoryProfileUnitOfWorkFactory,
)


def _source(
    digest: str,
    *,
    reference: str = "profile.toml",
    artifact_digest: str | None = None,
) -> ProfileSource:
    return ProfileSource(
        kind=ProfileSourceKind.LOCAL_FILE,
        reference=reference,
        content_sha256=digest,
        artifact_sha256=artifact_digest,
    )


def _create_user(
    service: ProfileService,
    *,
    user_id: UUID,
    at: datetime,
    display_name: str = "Pessoa Ficticia",
) -> None:
    service.create_user(
        CreateUserCommand(
            user_id=user_id,
            display_name=display_name,
            recorded_at=at,
        )
    )


def _resume_command(
    *,
    user_id: UUID,
    at: datetime,
    content: ResumeContent,
    digest: str = "a" * 64,
    reference: str = "resume.txt",
    actor: str = "test-import",
) -> AddResumeVersionCommand:
    return AddResumeVersionCommand(
        user_id=user_id,
        recorded_at=at,
        actor=actor,
        source=_source(digest, reference=reference),
        content=content,
    )


def _preference_command(
    *,
    user_id: UUID,
    at: datetime,
    content: PreferenceContent,
    digest: str = "b" * 64,
    reference: str = "preferences.toml",
    actor: str = "test-import",
) -> AddPreferenceVersionCommand:
    return AddPreferenceVersionCommand(
        user_id=user_id,
        recorded_at=at,
        actor=actor,
        source=_source(digest, reference=reference),
        content=content,
    )


def _import_command(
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
        user_display_name="Nome da Conta Ficticia",
        recorded_at=at,
        actor="test-import",
        resume_source=_source(resume_digest),
        resume=resume,
        preference_source=_source(preference_digest),
        preferences=preferences,
    )


def test_create_and_get_user_and_reject_duplicate(
    reference_time: datetime,
    profile_user_id: UUID,
) -> None:
    service = ProfileService(InMemoryProfileUnitOfWorkFactory())
    command = CreateUserCommand(
        user_id=profile_user_id,
        display_name="Pessoa Ficticia",
        recorded_at=reference_time,
    )

    created = service.create_user(command)

    assert service.get_user(profile_user_id) == created
    assert created.revision == 0
    with pytest.raises(ProfileDuplicateError, match="already exists"):
        service.create_user(command)


def test_resume_versions_preserve_history_and_select_latest(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
) -> None:
    service = ProfileService(InMemoryProfileUnitOfWorkFactory())
    _create_user(service, user_id=profile_user_id, at=reference_time)
    first = service.add_resume_version(
        _resume_command(
            user_id=profile_user_id,
            at=reference_time,
            content=resume_content,
        )
    )
    changed = resume_content.model_copy(
        update={"professional_summary": "Segundo resumo inteiramente ficticio."}
    )
    second = service.add_resume_version(
        _resume_command(
            user_id=profile_user_id,
            at=reference_time + timedelta(minutes=1),
            content=changed,
            digest="c" * 64,
        )
    )

    history = service.list_resume_versions(profile_user_id)

    assert first.created and second.created
    assert [version.version_number for version in history] == [1, 2]
    assert history[0] == first.version
    assert history[0].content == resume_content
    assert service.get_current_resume(profile_user_id) == second.version


def test_resume_access_is_isolated_between_users(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
) -> None:
    repository = InMemoryProfileRepository()
    service = ProfileService(InMemoryProfileUnitOfWorkFactory(repository))
    other_user_id = uuid4()
    _create_user(service, user_id=profile_user_id, at=reference_time)
    _create_user(service, user_id=other_user_id, at=reference_time)
    first = service.add_resume_version(
        _resume_command(
            user_id=profile_user_id,
            at=reference_time,
            content=resume_content,
        )
    )
    other_content = resume_content.model_copy(update={"candidate_name": "Outra Pessoa"})
    second = service.add_resume_version(
        _resume_command(
            user_id=other_user_id,
            at=reference_time,
            content=other_content,
        )
    )

    assert service.list_resume_versions(profile_user_id) == [first.version]
    assert service.list_resume_versions(other_user_id) == [second.version]
    assert repository.get_resume_version(other_user_id, first.version.resume_version_id) is None


def test_preference_versions_preserve_history_and_are_isolated(
    reference_time: datetime,
    profile_user_id: UUID,
    preference_content: PreferenceContent,
) -> None:
    service = ProfileService(InMemoryProfileUnitOfWorkFactory())
    other_user_id = uuid4()
    _create_user(service, user_id=profile_user_id, at=reference_time)
    _create_user(service, user_id=other_user_id, at=reference_time)
    first = service.add_preference_version(
        _preference_command(
            user_id=profile_user_id,
            at=reference_time,
            content=preference_content,
        )
    )
    changed = preference_content.model_copy(update={"remote_brazil": False})
    second = service.add_preference_version(
        _preference_command(
            user_id=profile_user_id,
            at=reference_time + timedelta(minutes=1),
            content=changed,
            digest="c" * 64,
        )
    )
    other = service.add_preference_version(
        _preference_command(
            user_id=other_user_id,
            at=reference_time,
            content=preference_content,
        )
    )

    assert service.list_preference_versions(profile_user_id) == [
        first.version,
        second.version,
    ]
    assert service.list_preference_versions(other_user_id) == [other.version]
    assert service.get_current_preferences(profile_user_id) == second.version


def test_active_version_reimport_is_idempotent(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
) -> None:
    service = ProfileService(InMemoryProfileUnitOfWorkFactory())
    _create_user(service, user_id=profile_user_id, at=reference_time)
    command = _resume_command(
        user_id=profile_user_id,
        at=reference_time,
        content=resume_content,
    )
    first = service.add_resume_version(command)
    repeated = service.add_resume_version(
        command.model_copy(update={"recorded_at": reference_time + timedelta(minutes=1)})
    )

    assert first.created
    assert not repeated.created
    assert repeated.version == first.version
    assert service.list_resume_versions(profile_user_id) == [first.version]


def test_active_preference_reimport_is_idempotent(
    reference_time: datetime,
    profile_user_id: UUID,
    preference_content: PreferenceContent,
) -> None:
    service = ProfileService(InMemoryProfileUnitOfWorkFactory())
    _create_user(service, user_id=profile_user_id, at=reference_time)
    command = _preference_command(
        user_id=profile_user_id,
        at=reference_time,
        content=preference_content,
    )
    first = service.add_preference_version(command)
    repeated = service.add_preference_version(
        command.model_copy(update={"recorded_at": reference_time + timedelta(minutes=1)})
    )

    assert first.created
    assert not repeated.created
    assert repeated.version == first.version
    assert service.list_preference_versions(profile_user_id) == [first.version]


def test_restoring_historical_resume_creates_new_version(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
) -> None:
    service = ProfileService(InMemoryProfileUnitOfWorkFactory())
    _create_user(service, user_id=profile_user_id, at=reference_time)
    first_command = _resume_command(
        user_id=profile_user_id,
        at=reference_time,
        content=resume_content,
    )
    first = service.add_resume_version(first_command)
    changed = resume_content.model_copy(
        update={"professional_summary": "Estado B inteiramente ficticio."}
    )
    service.add_resume_version(
        _resume_command(
            user_id=profile_user_id,
            at=reference_time + timedelta(minutes=1),
            content=changed,
            digest="c" * 64,
        )
    )
    restored = service.add_resume_version(
        first_command.model_copy(update={"recorded_at": reference_time + timedelta(minutes=2)})
    )

    assert restored.created
    assert restored.version.version_number == 3
    assert restored.version.content == first.version.content
    assert restored.version.resume_version_id != first.version.resume_version_id


@pytest.mark.parametrize(
    ("reference", "actor"),
    [
        ("another-source.txt", "test-import"),
        ("resume.txt", "another-actor"),
    ],
)
def test_changed_provenance_creates_new_version(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
    reference: str,
    actor: str,
) -> None:
    service = ProfileService(InMemoryProfileUnitOfWorkFactory())
    _create_user(service, user_id=profile_user_id, at=reference_time)
    service.add_resume_version(
        _resume_command(
            user_id=profile_user_id,
            at=reference_time,
            content=resume_content,
        )
    )

    result = service.add_resume_version(
        _resume_command(
            user_id=profile_user_id,
            at=reference_time + timedelta(minutes=1),
            content=resume_content,
            reference=reference,
            actor=actor,
        )
    )

    assert result.created
    assert result.version.version_number == 2


def test_same_hash_with_different_historical_content_is_rejected(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
) -> None:
    service = ProfileService(InMemoryProfileUnitOfWorkFactory())
    _create_user(service, user_id=profile_user_id, at=reference_time)
    service.add_resume_version(
        _resume_command(
            user_id=profile_user_id,
            at=reference_time,
            content=resume_content,
        )
    )
    conflicting = resume_content.model_copy(
        update={"professional_summary": "Conteudo diferente com hash conflitante."}
    )

    with pytest.raises(ProfileImportConflictError, match="same resume content hash"):
        service.add_resume_version(
            _resume_command(
                user_id=profile_user_id,
                at=reference_time + timedelta(minutes=1),
                content=conflicting,
            )
        )


def test_import_keeps_user_identity_independent_from_resume(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
    preference_content: PreferenceContent,
) -> None:
    service = ProfileService(InMemoryProfileUnitOfWorkFactory())
    command = _import_command(
        user_id=profile_user_id,
        at=reference_time,
        resume=resume_content,
        preferences=preference_content,
    )

    result = service.import_profile(command)

    assert result.user.display_name == "Nome da Conta Ficticia"
    assert result.resume_version.content.candidate_name == "Pessoa Ficticia"
    assert service.get_active_profile(profile_user_id).user == result.user


def test_combined_profile_import_is_idempotent(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
    preference_content: PreferenceContent,
) -> None:
    repository = InMemoryProfileRepository()
    service = ProfileService(InMemoryProfileUnitOfWorkFactory(repository))
    command = _import_command(
        user_id=profile_user_id,
        at=reference_time,
        resume=resume_content,
        preferences=preference_content,
    )
    first = service.import_profile(command)
    repeated = service.import_profile(
        command.model_copy(update={"recorded_at": reference_time + timedelta(minutes=1)})
    )

    assert first.resume_created and first.preference_created
    assert not repeated.resume_created
    assert not repeated.preference_created
    assert repeated.user == first.user
    assert repository.list_resume_versions(profile_user_id) == [first.resume_version]
    assert repository.list_preference_versions(profile_user_id) == [first.preference_version]


def test_combined_import_can_change_only_preferences(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
    preference_content: PreferenceContent,
) -> None:
    repository = InMemoryProfileRepository()
    service = ProfileService(InMemoryProfileUnitOfWorkFactory(repository))
    command = _import_command(
        user_id=profile_user_id,
        at=reference_time,
        resume=resume_content,
        preferences=preference_content,
    )
    service.import_profile(command)
    changed_preferences = preference_content.model_copy(update={"remote_brazil": False})

    changed = service.import_profile(
        command.model_copy(
            update={
                "recorded_at": reference_time + timedelta(minutes=1),
                "preference_source": _source("c" * 64),
                "preferences": changed_preferences,
            }
        )
    )

    assert not changed.resume_created
    assert changed.preference_created
    assert len(repository.list_resume_versions(profile_user_id)) == 1
    assert len(repository.list_preference_versions(profile_user_id)) == 2


def test_profile_rejects_missing_state_and_stale_timestamp(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
) -> None:
    service = ProfileService(InMemoryProfileUnitOfWorkFactory())
    with pytest.raises(ProfileNotFoundError, match="user was not found"):
        service.get_user(profile_user_id)

    _create_user(service, user_id=profile_user_id, at=reference_time)
    with pytest.raises(ProfileNotFoundError, match="no active resume"):
        service.get_current_resume(profile_user_id)
    with pytest.raises(IncompleteProfileError, match="no complete active snapshot"):
        service.get_active_profile(profile_user_id)
    with pytest.raises(ProfileConcurrencyError, match="current user revision"):
        service.add_resume_version(
            _resume_command(
                user_id=profile_user_id,
                at=reference_time - timedelta(seconds=1),
                content=resume_content,
            )
        )

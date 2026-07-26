"""Profile persistence integration tests against real PostgreSQL."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from threading import Event
from uuid import UUID

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, text

from job_hunter.application.profile import (
    AddPreferenceVersionCommand,
    AddResumeVersionCommand,
    CreateUserCommand,
    ImportProfileCommand,
    ProfileService,
)
from job_hunter.application.profile_errors import (
    ProfileImportConflictError,
    ProfileReferenceError,
)
from job_hunter.domain.enums import ProfileSourceKind
from job_hunter.domain.profile import (
    PreferenceContent,
    ProfileSource,
    ResumeContent,
    ResumeVersion,
)
from job_hunter.infrastructure.database.profile_uow import (
    SqlAlchemyProfileUnitOfWorkFactory,
)
from job_hunter.infrastructure.local_profile_import import build_local_profile_import

pytestmark = pytest.mark.postgresql


def _source(digest: str) -> ProfileSource:
    return ProfileSource(
        kind=ProfileSourceKind.LOCAL_FILE,
        reference="profile.toml",
        content_sha256=digest,
    )


def test_migration_reaches_declared_head(postgresql_engine: Engine) -> None:
    with postgresql_engine.connect() as connection:
        revision = connection.scalar(text("SELECT version_num FROM alembic_version"))

    declared_head = ScriptDirectory.from_config(Config("alembic.ini")).get_current_head()
    assert revision == declared_head


def test_profile_survives_new_service_and_preserves_json_snapshots(
    postgresql_engine: Engine,
    reference_time: datetime,
) -> None:
    factory = SqlAlchemyProfileUnitOfWorkFactory(postgresql_engine)
    service = ProfileService(factory)
    command = build_local_profile_import(
        Path("config/profile_import.example.toml"),
        allowed_root=Path("config"),
        recorded_at=reference_time,
    )

    imported = service.import_profile(command)
    restarted_service = ProfileService(SqlAlchemyProfileUnitOfWorkFactory(postgresql_engine))
    reloaded = restarted_service.get_active_profile(command.user_id)
    repeated = restarted_service.import_profile(command)

    assert reloaded.user == imported.user
    assert reloaded.resume == imported.resume_version
    assert reloaded.preferences == imported.preference_version
    assert reloaded.resume.source.artifact_sha256 is not None
    assert not repeated.resume_created
    assert not repeated.preference_created
    assert len(restarted_service.list_resume_versions(command.user_id)) == 1
    assert len(restarted_service.list_preference_versions(command.user_id)) == 1


def test_postgresql_rolls_back_partial_profile_import(
    postgresql_engine: Engine,
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
    preference_content: PreferenceContent,
) -> None:
    service = ProfileService(SqlAlchemyProfileUnitOfWorkFactory(postgresql_engine))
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
                preferences=preference_content.model_copy(update={"remote_brazil": False}),
            )
        )

    assert service.get_user(profile_user_id) == user_before_failure
    assert service.list_resume_versions(profile_user_id) == []
    assert len(service.list_preference_versions(profile_user_id)) == 1


def test_user_row_lock_serializes_profile_version_allocation(
    postgresql_engine: Engine,
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
) -> None:
    factory = SqlAlchemyProfileUnitOfWorkFactory(postgresql_engine)
    service = ProfileService(factory)
    service.create_user(
        CreateUserCommand(
            user_id=profile_user_id,
            display_name="Pessoa Ficticia",
            recorded_at=reference_time,
        )
    )
    second_started = Event()
    second_content = resume_content.model_copy(
        update={"professional_summary": "Segunda versao ficticia."}
    )

    def add_second_version() -> ResumeVersion:
        second_started.set()
        return service.add_resume_version(
            AddResumeVersionCommand(
                user_id=profile_user_id,
                recorded_at=reference_time + timedelta(minutes=2),
                actor="thread-two",
                source=_source("b" * 64),
                content=second_content,
            )
        ).version

    with factory() as first_unit_of_work:
        user = first_unit_of_work.profiles.get_user_for_update(profile_user_id)
        assert user is not None
        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(add_second_version)
            assert second_started.wait(timeout=2)
            first_version = ResumeVersion(
                user_id=profile_user_id,
                version_number=1,
                created_at=reference_time + timedelta(minutes=1),
                created_by="thread-one",
                source=_source("a" * 64),
                content=resume_content,
            )
            first_unit_of_work.profiles.save_resume_version(first_version)
            first_unit_of_work.profiles.save_user(
                user.activate_versions(
                    updated_at=reference_time + timedelta(minutes=1),
                    resume_version_id=first_version.resume_version_id,
                )
            )
            first_unit_of_work.commit()
            second_version = future.result(timeout=5)

    history = service.list_resume_versions(profile_user_id)
    assert [version.version_number for version in history] == [1, 2]
    assert second_version.version_number == 2


def test_database_rejects_active_version_owned_by_another_user(
    postgresql_engine: Engine,
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
) -> None:
    factory = SqlAlchemyProfileUnitOfWorkFactory(postgresql_engine)
    service = ProfileService(factory)
    other_user_id = UUID("00000000-0000-4000-8000-000000000100")
    service.create_user(
        CreateUserCommand(
            user_id=profile_user_id,
            display_name="Pessoa Ficticia",
            recorded_at=reference_time,
        )
    )
    service.create_user(
        CreateUserCommand(
            user_id=other_user_id,
            display_name="Outra Pessoa Ficticia",
            recorded_at=reference_time,
        )
    )
    version = service.add_resume_version(
        AddResumeVersionCommand(
            user_id=profile_user_id,
            recorded_at=reference_time,
            actor="test",
            source=_source("a" * 64),
            content=resume_content,
        )
    ).version

    with pytest.raises(ProfileReferenceError), factory() as unit_of_work:
        other_user = unit_of_work.profiles.get_user_for_update(other_user_id)
        assert other_user is not None
        unit_of_work.profiles.save_user(
            other_user.activate_versions(
                updated_at=reference_time + timedelta(minutes=1),
                resume_version_id=version.resume_version_id,
            )
        )
        unit_of_work.commit()

    assert service.get_user(other_user_id).active_resume_version_id is None

"""Use-case tests for private canonical catalog imports."""

from datetime import datetime, timedelta
from uuid import UUID

import pytest
from pydantic import AnyHttpUrl

from job_hunter.application.catalog import (
    CatalogService,
    ImportManualJobCommand,
)
from job_hunter.application.catalog_errors import (
    CatalogConflictError,
    CatalogNotFoundError,
    CatalogReferenceError,
)
from job_hunter.application.profile import CreateUserCommand, ProfileService
from job_hunter.domain.catalog import CatalogScope, SourcePostingContent
from job_hunter.domain.enums import JobAvailability, Seniority, WorkMode
from job_hunter.infrastructure.catalog_memory_uow import (
    InMemoryCatalogUnitOfWorkFactory,
)
from job_hunter.infrastructure.profile_memory_repository import InMemoryProfileRepository
from job_hunter.infrastructure.profile_memory_uow import (
    InMemoryProfileUnitOfWorkFactory,
)


def _content(*, description: str = "Descricao ficticia original.") -> SourcePostingContent:
    return SourcePostingContent(
        availability=JobAvailability.OPEN,
        title="Pessoa Desenvolvedora Ficticia",
        company="Empresa Ficticia",
        work_mode=WorkMode.REMOTE,
        seniority=Seniority.MID,
        description=description,
        requirements=("Fundamento ficticio",),
    )


def _command(
    user_id: UUID,
    recorded_at: datetime,
    *,
    content: SourcePostingContent | None = None,
) -> ImportManualJobCommand:
    return ImportManualJobCommand(
        user_id=user_id,
        idempotency_key="fictional-job-001",
        recorded_at=recorded_at,
        original_url=AnyHttpUrl("https://jobs.example.test/fictional-job-001"),
        source_reference="manual-job.toml",
        artifact_sha256="a" * 64,
        content=content or _content(),
    )


def _services(
    user_id: UUID,
    reference_time: datetime,
) -> tuple[CatalogService, InMemoryCatalogUnitOfWorkFactory]:
    profiles = InMemoryProfileRepository()
    ProfileService(InMemoryProfileUnitOfWorkFactory(profiles)).create_user(
        CreateUserCommand(
            user_id=user_id,
            display_name="Pessoa Ficticia",
            recorded_at=reference_time,
        )
    )
    factory = InMemoryCatalogUnitOfWorkFactory(profile_repository=profiles)
    return CatalogService(factory), factory


def test_manual_import_creates_private_one_to_one_opportunity_and_is_idempotent(
    reference_time: datetime,
    profile_user_id: UUID,
) -> None:
    service, factory = _services(profile_user_id, reference_time)
    command = _command(profile_user_id, reference_time)

    created = service.import_manual_job(command)
    repeated = service.import_manual_job(command)

    assert created.posting.scope == CatalogScope.private(profile_user_id)
    assert created.opportunity.source_posting_ids == (created.posting.source_posting_id,)
    assert created.observation.source_reference == "manual-job.toml"
    assert created.observation.artifact_sha256 == "a" * 64
    assert created.posting_created
    assert created.observation_created
    assert repeated.posting == created.posting
    assert repeated.opportunity == created.opportunity
    assert not repeated.posting_created
    assert not repeated.observation_created
    assert (
        len(
            factory.catalog_repository.list_observations(
                CatalogScope.private(profile_user_id),
                created.posting.source_posting_id,
            )
        )
        == 1
    )


def test_changed_manual_content_appends_observation_without_replacing_opportunity(
    reference_time: datetime,
    profile_user_id: UUID,
) -> None:
    service, factory = _services(profile_user_id, reference_time)
    first = service.import_manual_job(_command(profile_user_id, reference_time))
    changed_at = reference_time + timedelta(minutes=1)

    changed = service.import_manual_job(
        _command(
            profile_user_id,
            changed_at,
            content=_content(description="Descricao ficticia revisada."),
        )
    )

    assert not changed.posting_created
    assert changed.observation_created
    assert changed.opportunity == first.opportunity
    assert changed.posting.current_observation_id == changed.observation.observation_id
    history = factory.catalog_repository.list_observations(
        CatalogScope.private(profile_user_id),
        first.posting.source_posting_id,
    )
    assert [item.observation_id for item in history] == [
        first.observation.observation_id,
        changed.observation.observation_id,
    ]


def test_same_manual_identity_is_isolated_between_users(
    reference_time: datetime,
    profile_user_id: UUID,
) -> None:
    other_user_id = UUID("00000000-0000-4000-8000-000000000100")
    profiles = InMemoryProfileRepository()
    profile_service = ProfileService(InMemoryProfileUnitOfWorkFactory(profiles))
    for user_id in (profile_user_id, other_user_id):
        profile_service.create_user(
            CreateUserCommand(
                user_id=user_id,
                display_name=f"Pessoa Ficticia {user_id}",
                recorded_at=reference_time,
            )
        )
    service = CatalogService(InMemoryCatalogUnitOfWorkFactory(profile_repository=profiles))

    first = service.import_manual_job(_command(profile_user_id, reference_time))
    second = service.import_manual_job(_command(other_user_id, reference_time))

    assert first.posting.source_posting_id != second.posting.source_posting_id
    assert first.opportunity.opportunity_id != second.opportunity.opportunity_id
    with pytest.raises(CatalogNotFoundError, match="not found"):
        service.get_private_opportunity(other_user_id, first.opportunity.opportunity_id)
    assert service.list_private_opportunities(profile_user_id) == [first.opportunity]
    assert service.list_private_opportunities(other_user_id) == [second.opportunity]


def test_manual_import_requires_owner_and_rolls_back_changed_same_time(
    reference_time: datetime,
    profile_user_id: UUID,
) -> None:
    empty_service = CatalogService(InMemoryCatalogUnitOfWorkFactory())
    with pytest.raises(CatalogReferenceError, match="existing user"):
        empty_service.import_manual_job(_command(profile_user_id, reference_time))

    service, factory = _services(profile_user_id, reference_time)
    first = service.import_manual_job(_command(profile_user_id, reference_time))
    with pytest.raises(CatalogConflictError, match="later observation time"):
        service.import_manual_job(
            _command(
                profile_user_id,
                reference_time,
                content=_content(description="Alteracao no mesmo instante."),
            )
        )

    scope = CatalogScope.private(profile_user_id)
    assert (
        factory.catalog_repository.get_posting(
            scope,
            first.posting.source_posting_id,
        )
        == first.posting
    )
    assert (
        len(
            factory.catalog_repository.list_observations(
                scope,
                first.posting.source_posting_id,
            )
        )
        == 1
    )


def test_manual_import_records_catalog_schema_two(
    reference_time: datetime,
    profile_user_id: UUID,
) -> None:
    service, _ = _services(profile_user_id, reference_time)
    content = _content().model_copy(update={"state_code": "SC"})

    created = service.import_manual_job(_command(profile_user_id, reference_time, content=content))

    assert created.observation.schema_version == "2"
    assert created.observation.content.state_code == "SC"

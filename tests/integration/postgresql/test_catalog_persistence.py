"""Canonical catalog integration tests against real PostgreSQL."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError

from job_hunter.application.catalog import CatalogService
from job_hunter.application.catalog_errors import CatalogConflictError, CatalogReferenceError
from job_hunter.application.profile import CreateUserCommand, ProfileService
from job_hunter.domain.catalog import (
    CatalogScope,
    Opportunity,
    SourcePosting,
    SourcePostingContent,
    SourcePostingObservation,
)
from job_hunter.domain.enums import (
    ConfidenceLevel,
    JobAvailability,
    SourceAccessMethod,
)
from job_hunter.infrastructure.database.catalog_uow import (
    SqlAlchemyCatalogUnitOfWorkFactory,
)
from job_hunter.infrastructure.database.profile_uow import (
    SqlAlchemyProfileUnitOfWorkFactory,
)
from job_hunter.infrastructure.local_job_import import build_local_manual_job_import

pytestmark = pytest.mark.postgresql


def _create_user(engine: Engine, user_id: UUID, at: datetime) -> None:
    ProfileService(SqlAlchemyProfileUnitOfWorkFactory(engine)).create_user(
        CreateUserCommand(
            user_id=user_id,
            display_name=f"Pessoa Ficticia {user_id}",
            recorded_at=at,
        )
    )


def test_private_manual_job_survives_restart_and_remains_idempotent(
    postgresql_engine: Engine,
    reference_time: datetime,
) -> None:
    command = build_local_manual_job_import(
        Path("config/manual_job_import.example.toml"),
        allowed_root=Path("config"),
        recorded_at=reference_time,
    )
    _create_user(postgresql_engine, command.user_id, reference_time)
    service = CatalogService(SqlAlchemyCatalogUnitOfWorkFactory(postgresql_engine))

    imported = service.import_manual_job(command)
    restarted = CatalogService(SqlAlchemyCatalogUnitOfWorkFactory(postgresql_engine))
    repeated = restarted.import_manual_job(command)

    assert (
        restarted.get_private_opportunity(
            command.user_id,
            imported.opportunity.opportunity_id,
        )
        == imported.opportunity
    )
    assert repeated.posting == imported.posting
    assert repeated.observation == imported.observation
    assert not repeated.posting_created
    assert not repeated.observation_created
    with SqlAlchemyCatalogUnitOfWorkFactory(postgresql_engine)() as unit_of_work:
        history = unit_of_work.catalog.list_observations(
            CatalogScope.private(command.user_id),
            imported.posting.source_posting_id,
        )
    assert history == [imported.observation]


def test_same_manual_key_is_concurrency_safe_and_tenant_scoped(
    postgresql_engine: Engine,
    reference_time: datetime,
    profile_user_id: UUID,
) -> None:
    command = build_local_manual_job_import(
        Path("config/manual_job_import.example.toml"),
        allowed_root=Path("config"),
        recorded_at=reference_time,
    ).model_copy(update={"user_id": profile_user_id})
    other_user_id = UUID("00000000-0000-4000-8000-000000000100")
    for user_id in (profile_user_id, other_user_id):
        _create_user(postgresql_engine, user_id, reference_time)
    service = CatalogService(SqlAlchemyCatalogUnitOfWorkFactory(postgresql_engine))

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(service.import_manual_job, command) for _ in range(2)]
        concurrent_results = [future.result(timeout=5) for future in futures]
    other = service.import_manual_job(command.model_copy(update={"user_id": other_user_id}))

    assert sum(result.posting_created for result in concurrent_results) == 1
    assert len({result.posting.source_posting_id for result in concurrent_results}) == 1
    assert concurrent_results[0].posting.source_posting_id != other.posting.source_posting_id
    assert len(service.list_private_opportunities(profile_user_id)) == 1
    assert len(service.list_private_opportunities(other_user_id)) == 1


def test_catalog_unit_of_work_rolls_back_partial_records(
    postgresql_engine: Engine,
    reference_time: datetime,
    profile_user_id: UUID,
) -> None:
    _create_user(postgresql_engine, profile_user_id, reference_time)
    scope = CatalogScope.private(profile_user_id)
    posting_id = uuid4()
    observation = SourcePostingObservation(
        source_posting_id=posting_id,
        observed_at=reference_time,
        source_reference="rollback-test",
        payload_sha256="a" * 64,
        ingestion_method=SourceAccessMethod.MANUAL_IMPORT,
        adapter_version="test-1",
        schema_version="1",
        content=SourcePostingContent(
            availability=JobAvailability.UNKNOWN,
            title="Vaga Ficticia",
            company="Empresa Ficticia",
            description="Conteudo ficticio para testar rollback.",
        ),
    )
    posting = SourcePosting(
        source_posting_id=posting_id,
        scope=scope,
        source_id="manual-entry",
        original_id="rollback-test",
        first_discovered_at=reference_time,
        last_observed_at=reference_time,
        current_observation_id=observation.observation_id,
    )

    with (
        pytest.raises(CatalogReferenceError, match="unknown or foreign"),
        SqlAlchemyCatalogUnitOfWorkFactory(postgresql_engine)() as unit_of_work,
    ):
        unit_of_work.catalog.save_observation(observation)
        unit_of_work.catalog.save_posting(posting)
        unit_of_work.catalog.save_opportunity(
            Opportunity(
                scope=scope,
                source_posting_ids=(posting_id, uuid4()),
                created_at=reference_time,
                updated_at=reference_time,
                deduplication_confidence=ConfidenceLevel.UNKNOWN,
                deduplication_reasons=("Teste ficticio de rollback.",),
            )
        )
        unit_of_work.commit()

    with postgresql_engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM catalog_source_postings")) == 0
        assert (
            connection.scalar(text("SELECT count(*) FROM catalog_source_posting_observations")) == 0
        )


def test_database_rejects_cross_scope_opportunity_membership(
    postgresql_engine: Engine,
    reference_time: datetime,
    profile_user_id: UUID,
) -> None:
    other_user_id = UUID("00000000-0000-4000-8000-000000000100")
    for user_id in (profile_user_id, other_user_id):
        _create_user(postgresql_engine, user_id, reference_time)
    base_command = build_local_manual_job_import(
        Path("config/manual_job_import.example.toml"),
        allowed_root=Path("config"),
        recorded_at=reference_time,
    )
    service = CatalogService(SqlAlchemyCatalogUnitOfWorkFactory(postgresql_engine))
    first = service.import_manual_job(base_command.model_copy(update={"user_id": profile_user_id}))
    second = service.import_manual_job(base_command.model_copy(update={"user_id": other_user_id}))

    with pytest.raises(IntegrityError), postgresql_engine.begin() as connection:
        connection.execute(
            text(
                "DELETE FROM catalog_opportunity_postings "
                "WHERE source_posting_id = :source_posting_id"
            ),
            {"source_posting_id": second.posting.source_posting_id},
        )
        connection.execute(
            text(
                "INSERT INTO catalog_opportunity_postings "
                "(opportunity_id, source_posting_id, scope_key) "
                "VALUES (:opportunity_id, :source_posting_id, :scope_key)"
            ),
            {
                "opportunity_id": first.opportunity.opportunity_id,
                "source_posting_id": second.posting.source_posting_id,
                "scope_key": CatalogScope.private(profile_user_id).key,
            },
        )


def test_postgresql_rejects_a_current_projection_that_disagrees_with_observation(
    postgresql_engine: Engine,
    reference_time: datetime,
) -> None:
    posting_id = uuid4()
    observation = SourcePostingObservation(
        source_posting_id=posting_id,
        observed_at=reference_time,
        source_reference="projection-consistency-test",
        payload_sha256="b" * 64,
        ingestion_method=SourceAccessMethod.PUBLIC_PAGE,
        adapter_version="test-1",
        schema_version="1",
        content=SourcePostingContent(
            availability=JobAvailability.OPEN,
            title="Vaga Ficticia",
            company="Empresa Ficticia",
            description="Conteudo ficticio para validar a projecao atual.",
        ),
    )
    posting = SourcePosting(
        source_posting_id=posting_id,
        scope=CatalogScope.shared(),
        source_id="public-source",
        original_id="projection-test",
        first_discovered_at=reference_time,
        last_observed_at=reference_time,
        availability=JobAvailability.CLOSED,
        current_observation_id=observation.observation_id,
    )

    with (
        pytest.raises(CatalogConflictError, match="availability must match"),
        SqlAlchemyCatalogUnitOfWorkFactory(postgresql_engine)() as unit_of_work,
    ):
        unit_of_work.catalog.save_observation(observation)
        unit_of_work.catalog.save_posting(posting)

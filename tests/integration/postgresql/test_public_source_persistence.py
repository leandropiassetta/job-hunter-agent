"""PostgreSQL coverage for shared public-source catalog writes."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from pydantic import AnyHttpUrl
from sqlalchemy import Engine

from job_hunter.application.catalog import CatalogService, ImportPublicJobCommand
from job_hunter.domain.catalog import CatalogScope, SourcePostingContent
from job_hunter.domain.enums import JobAvailability, SourceAccessMethod
from job_hunter.infrastructure.database import SqlAlchemyCatalogUnitOfWorkFactory


def _command(reference_time: datetime) -> ImportPublicJobCommand:
    return ImportPublicJobCommand(
        source_id="greenhouse-empresa-ficticia",
        original_id="101",
        recorded_at=reference_time,
        original_url=AnyHttpUrl("https://jobs.example.test/jobs/101"),
        source_reference="https://boards-api.greenhouse.io/fictitious",
        payload_sha256="a" * 64,
        artifact_sha256="b" * 64,
        ingestion_method=SourceAccessMethod.OFFICIAL_API,
        adapter_version="greenhouse-job-board-1",
        schema_version="1",
        content=SourcePostingContent(
            availability=JobAvailability.OPEN,
            title="Backend Engineer Ficticio",
            company="Empresa Ficticia",
            description="Descricao publica inteiramente ficticia.",
        ),
    )


def test_public_import_persists_shared_identity_and_is_idempotent(
    postgresql_engine: Engine,
    reference_time: datetime,
) -> None:
    service = CatalogService(SqlAlchemyCatalogUnitOfWorkFactory(postgresql_engine))
    command = _command(reference_time)

    first = service.import_public_job(command)
    checked_again_at = reference_time + timedelta(minutes=1)
    second = service.import_public_job(_command(checked_again_at))

    assert first.posting.scope == CatalogScope.shared()
    assert first.posting_created
    assert not second.posting_created
    assert not second.observation_created
    assert second.posting.last_observed_at == checked_again_at
    assert second.posting.last_confirmed_open_at == checked_again_at
    assert second.posting.current_observation_id == first.posting.current_observation_id
    assert second.opportunity == first.opportunity
    with SqlAlchemyCatalogUnitOfWorkFactory(postgresql_engine)() as unit_of_work:
        assert unit_of_work.catalog.list_postings(CatalogScope.shared()) == [second.posting]
        assert unit_of_work.catalog.list_observations(
            CatalogScope.shared(),
            first.posting.source_posting_id,
        ) == [first.observation]


def test_public_identity_lock_serializes_concurrent_first_import(
    postgresql_engine: Engine,
    reference_time: datetime,
) -> None:
    service = CatalogService(SqlAlchemyCatalogUnitOfWorkFactory(postgresql_engine))
    command = _command(reference_time)

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(service.import_public_job, command) for _ in range(2)]
        results = [future.result(timeout=5) for future in futures]

    assert sum(result.posting_created for result in results) == 1
    assert len({result.posting.source_posting_id for result in results}) == 1

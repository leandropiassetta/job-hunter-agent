"""Use-case tests for shared public-source synchronization."""

import asyncio
from datetime import datetime, timedelta

import pytest
from pydantic import AnyHttpUrl, AwareDatetime

from job_hunter.application.catalog import (
    CatalogService,
    ImportPublicJobCommand,
)
from job_hunter.application.catalog_errors import CatalogConflictError
from job_hunter.application.public_sources import (
    PublicCollectionBatch,
    PublicCollectionError,
    PublicJobRecord,
    PublicSourceConnectorError,
    PublicSourceSyncService,
)
from job_hunter.domain.catalog import CatalogScope, SourcePostingContent
from job_hunter.domain.enums import JobAvailability, SourceAccessMethod, WorkMode
from job_hunter.infrastructure.catalog_memory_uow import (
    InMemoryCatalogUnitOfWorkFactory,
)


def _content(description: str = "Descricao publica ficticia.") -> SourcePostingContent:
    return SourcePostingContent(
        availability=JobAvailability.OPEN,
        title="Backend Engineer Ficticio",
        company="Empresa Ficticia",
        work_mode=WorkMode.REMOTE,
        description=description,
    )


def _command(
    reference_time: datetime,
    *,
    payload_sha256: str = "a" * 64,
    content: SourcePostingContent | None = None,
) -> ImportPublicJobCommand:
    return ImportPublicJobCommand(
        source_id="greenhouse-empresa-ficticia",
        original_id="101",
        recorded_at=reference_time,
        original_url=AnyHttpUrl("https://jobs.example.test/jobs/101"),
        source_reference=(
            "https://boards-api.greenhouse.io/v1/boards/empresa-ficticia/jobs?content=true"
        ),
        payload_sha256=payload_sha256,
        artifact_sha256=payload_sha256,
        ingestion_method=SourceAccessMethod.OFFICIAL_API,
        adapter_version="greenhouse-job-board-1",
        schema_version="1",
        content=content or _content(),
    )


def test_public_import_is_shared_idempotent_and_append_only(
    reference_time: datetime,
) -> None:
    factory = InMemoryCatalogUnitOfWorkFactory()
    service = CatalogService(factory)

    created = service.import_public_job(_command(reference_time))
    repeated = service.import_public_job(_command(reference_time + timedelta(minutes=1)))
    changed = service.import_public_job(
        _command(
            reference_time + timedelta(minutes=2),
            payload_sha256="b" * 64,
            content=_content("Descricao publica ficticia atualizada."),
        )
    )
    reprocessed = service.import_public_job(
        _command(
            reference_time + timedelta(minutes=3),
            payload_sha256="b" * 64,
            content=_content("Descricao publica ficticia atualizada."),
        ).model_copy(update={"adapter_version": "greenhouse-job-board-2"})
    )

    assert created.posting.scope == CatalogScope.shared()
    assert created.posting_created
    assert not repeated.posting_created
    assert not repeated.observation_created
    assert repeated.observation == created.observation
    assert repeated.opportunity == created.opportunity
    assert repeated.posting.last_observed_at == reference_time + timedelta(minutes=1)
    assert repeated.posting.last_confirmed_open_at == repeated.posting.last_observed_at
    assert changed.observation_created
    assert reprocessed.observation_created
    assert changed.opportunity.opportunity_id == created.opportunity.opportunity_id
    assert reprocessed.opportunity.updated_at == reference_time + timedelta(minutes=3)
    history = factory.catalog_repository.list_observations(
        CatalogScope.shared(),
        created.posting.source_posting_id,
    )
    assert [observation.payload_sha256 for observation in history] == [
        "a" * 64,
        "b" * 64,
        "b" * 64,
    ]
    assert [observation.adapter_version for observation in history] == [
        "greenhouse-job-board-1",
        "greenhouse-job-board-1",
        "greenhouse-job-board-2",
    ]


def test_stale_cache_replay_preserves_current_public_posting(
    reference_time: datetime,
) -> None:
    service = CatalogService(InMemoryCatalogUnitOfWorkFactory())
    initial_command = _command(reference_time)
    service.import_public_job(initial_command)
    changed = service.import_public_job(
        _command(
            reference_time + timedelta(minutes=1),
            payload_sha256="b" * 64,
            content=_content("Descricao publica ficticia atualizada."),
        )
    )

    cached = service.import_public_job(
        initial_command.model_copy(update={"served_from_cache": True})
    )

    assert not cached.observation_created
    assert cached.posting == changed.posting
    assert cached.observation == changed.observation
    with pytest.raises(CatalogConflictError, match="cannot precede"):
        service.import_public_job(initial_command)


class _FictitiousConnector:
    def __init__(self, batch: PublicCollectionBatch) -> None:
        self._batch = batch

    async def collect(self, *, retrieved_at: AwareDatetime) -> PublicCollectionBatch:
        assert retrieved_at == self._batch.retrieved_at
        return self._batch


class _FailingConnector:
    async def collect(self, *, retrieved_at: AwareDatetime) -> PublicCollectionBatch:
        raise PublicSourceConnectorError("fictitious remote failure")


def test_synchronization_preserves_connector_errors_and_imports_valid_records(
    reference_time: datetime,
) -> None:
    record = PublicJobRecord(
        original_id="101",
        original_url=AnyHttpUrl("https://jobs.example.test/jobs/101"),
        payload_sha256="a" * 64,
        artifact_sha256="b" * 64,
        content=_content(),
    )
    batch = PublicCollectionBatch(
        source_id="greenhouse-empresa-ficticia",
        retrieved_at=reference_time,
        source_reference="https://boards-api.greenhouse.io/fictitious",
        ingestion_method=SourceAccessMethod.OFFICIAL_API,
        adapter_version="fictitious-1",
        schema_version="1",
        response_sha256="c" * 64,
        total_reported=2,
        records=(record,),
        errors=(
            PublicCollectionError(
                original_id="102",
                code="invalid_source_record",
                message="Fictitious invalid record.",
            ),
        ),
    )
    factory = InMemoryCatalogUnitOfWorkFactory()

    result = asyncio.run(
        PublicSourceSyncService(
            _FictitiousConnector(batch),
            CatalogService(factory),
        ).synchronize(retrieved_at=reference_time)
    )

    assert result.created_count == 1
    assert result.updated_count == 0
    assert result.unchanged_count == 0
    assert len(result.errors) == 1
    assert len(factory.catalog_repository.list_postings(CatalogScope.shared())) == 1


def test_remote_failure_cannot_mutate_existing_catalog(
    reference_time: datetime,
) -> None:
    factory = InMemoryCatalogUnitOfWorkFactory()

    with pytest.raises(PublicSourceConnectorError, match="remote failure"):
        asyncio.run(
            PublicSourceSyncService(
                _FailingConnector(),
                CatalogService(factory),
            ).synchronize(retrieved_at=reference_time)
        )

    assert factory.catalog_repository.list_postings(CatalogScope.shared()) == []

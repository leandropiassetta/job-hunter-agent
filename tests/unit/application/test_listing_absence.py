"""Absence from a complete remote listing (ADR-0027, decision 4)."""

from __future__ import annotations

from datetime import datetime, timedelta

from pydantic import AnyHttpUrl

from job_hunter.application.catalog import CatalogService, MarkPublicJobAbsentCommand
from job_hunter.application.catalog_errors import CatalogPersistenceError
from job_hunter.application.public_sources import (
    PublicCollectionBatch,
    PublicCollectionError,
    PublicJobRecord,
    PublicSourceSyncResult,
    PublicSourceSyncService,
)
from job_hunter.domain.catalog import CatalogScope, SourcePosting, SourcePostingContent
from job_hunter.domain.enums import JobAvailability, SourceAccessMethod, WorkMode
from job_hunter.infrastructure.catalog_memory_uow import InMemoryCatalogUnitOfWorkFactory

SOURCE_ID = "greenhouse-empresa-ficticia"


def _content(availability: JobAvailability = JobAvailability.OPEN) -> SourcePostingContent:
    return SourcePostingContent(
        availability=availability,
        title="Backend Engineer Ficticio",
        company="Empresa Ficticia",
        work_mode=WorkMode.REMOTE,
        description="Descricao publica ficticia.",
    )


def _record(original_id: str) -> PublicJobRecord:
    digest = format(int(original_id), "064x")
    return PublicJobRecord(
        original_id=original_id,
        original_url=AnyHttpUrl(f"https://jobs.example.test/jobs/{original_id}"),
        payload_sha256=digest,
        artifact_sha256=digest,
        content=_content(),
    )


def _batch(
    retrieved_at: datetime,
    records: tuple[str, ...],
    *,
    errors: tuple[PublicCollectionError, ...] = (),
    total: int | None = None,
    source_id: str = SOURCE_ID,
    response_sha256: str = "c" * 64,
    cached_at: datetime | None = None,
    complete_listing: bool = True,
) -> PublicCollectionBatch:
    return PublicCollectionBatch(
        source_id=source_id,
        retrieved_at=retrieved_at,
        source_reference="https://boards-api.greenhouse.io/v1/boards/ficticia/jobs",
        ingestion_method=SourceAccessMethod.OFFICIAL_API,
        adapter_version="greenhouse-job-board-ficticio",
        schema_version="1",
        response_sha256=response_sha256,
        total_reported=len(records) + len(errors) if total is None else total,
        served_from_cache=cached_at is not None,
        cache_stored_at=cached_at,
        complete_listing=complete_listing,
        records=tuple(_record(item) for item in records),
        errors=errors,
    )


class _Env:
    def __init__(self) -> None:
        self.factory = InMemoryCatalogUnitOfWorkFactory()
        self.catalog = CatalogService(self.factory)

    def sync(self, batch: PublicCollectionBatch) -> PublicSourceSyncResult:
        return PublicSourceSyncService(_NoConnector(), self.catalog).import_batch(batch)

    def posting(self, original_id: str, source_id: str = SOURCE_ID) -> SourcePosting:
        posting = self.factory.catalog_repository.get_posting_by_identity(
            CatalogScope.shared(), source_id, original_id
        )
        assert posting is not None
        return posting

    def history(self, original_id: str) -> list[JobAvailability]:
        posting = self.posting(original_id)
        return [
            item.content.availability
            for item in self.factory.catalog_repository.list_observations(
                CatalogScope.shared(), posting.source_posting_id
            )
        ]


class _NoConnector:
    async def collect(self, *, retrieved_at: datetime) -> PublicCollectionBatch:
        raise AssertionError("absence tests never collect")


def test_complete_remote_listing_marks_missing_open_posting_possibly_closed(
    reference_time: datetime,
) -> None:
    env = _Env()
    env.sync(_batch(reference_time, ("101", "102")))
    later = reference_time + timedelta(hours=1)

    result = env.sync(_batch(later, ("101",), response_sha256="d" * 64))

    absent = env.posting("102")
    assert result.absent_count == 1
    assert result.errors == ()
    assert result.absence_errors == ()
    assert absent.availability is JobAvailability.POSSIBLY_CLOSED
    assert absent.last_observed_at == later
    assert absent.last_confirmed_open_at == reference_time
    observation = env.factory.catalog_repository.get_observation(
        CatalogScope.shared(), absent.current_observation_id
    )
    assert observation is not None
    assert observation.observed_at == later
    assert observation.payload_sha256 == "d" * 64
    assert observation.artifact_sha256 is None
    assert observation.content == _content(JobAvailability.POSSIBLY_CLOSED)
    opportunity = env.factory.catalog_repository.get_opportunity_by_posting(
        CatalogScope.shared(), absent.source_posting_id
    )
    assert opportunity is not None
    assert opportunity.updated_at == later
    assert env.posting("101").availability is JobAvailability.OPEN
    assert env.posting("101").last_confirmed_open_at == later


def test_identified_collection_error_keeps_the_posting_present(
    reference_time: datetime,
) -> None:
    env = _Env()
    env.sync(_batch(reference_time, ("101", "102")))
    error = PublicCollectionError(
        original_id="102", code="invalid_source_record", message="Registro ficticio invalido."
    )

    result = env.sync(_batch(reference_time + timedelta(hours=1), ("101",), errors=(error,)))

    assert result.absent_count == 0
    assert env.posting("102").availability is JobAvailability.OPEN
    assert env.history("102") == [JobAvailability.OPEN]


def test_incomplete_listing_never_infers_absence(reference_time: datetime) -> None:
    env = _Env()
    env.sync(_batch(reference_time, ("101", "102")))
    later = reference_time + timedelta(hours=1)
    anonymous = PublicCollectionError(code="invalid_source_record", message="Registro sem id.")

    short = env.sync(_batch(later, ("101",), total=2))
    unidentified = env.sync(_batch(later + timedelta(minutes=1), ("101",), errors=(anonymous,)))

    assert short.absent_count == 0
    assert unidentified.absent_count == 0
    assert env.history("102") == [JobAvailability.OPEN]


def test_listing_without_declared_completeness_never_infers_absence(
    reference_time: datetime,
) -> None:
    """ADR-0028, decision 2: a closed count alone does not prove a full listing."""

    env = _Env()
    env.sync(_batch(reference_time, ("101", "102")))

    result = env.sync(_batch(reference_time + timedelta(hours=1), ("101",), complete_listing=False))

    assert result.absent_count == 0
    assert env.history("102") == [JobAvailability.OPEN]


def test_batch_stored_before_the_completeness_field_counts_as_incomplete(
    reference_time: datetime,
) -> None:
    stored = _batch(reference_time, ("101",)).model_dump(mode="json")
    del stored["complete_listing"]

    assert PublicCollectionBatch.model_validate(stored).complete_listing is False


def test_cached_replay_reapplies_the_original_evidence_idempotently(
    reference_time: datetime,
) -> None:
    env = _Env()
    env.sync(_batch(reference_time, ("101", "102")))
    listed_at = reference_time + timedelta(hours=1)
    cached = _batch(listed_at, ("101",), cached_at=listed_at)

    first = env.sync(cached)
    replay = env.sync(cached)

    assert first.absent_count == 1
    assert replay.absent_count == 0
    absent = env.posting("102")
    assert absent.last_observed_at == listed_at
    assert absent.last_confirmed_open_at == reference_time
    assert env.history("102") == [JobAvailability.OPEN, JobAvailability.POSSIBLY_CLOSED]


def test_older_listing_cannot_mark_a_more_recent_posting(reference_time: datetime) -> None:
    env = _Env()
    env.sync(_batch(reference_time + timedelta(hours=2), ("101", "102")))

    result = env.sync(
        _batch(reference_time, ("101",), cached_at=reference_time + timedelta(hours=3))
    )

    assert result.absent_count == 0
    assert env.history("102") == [JobAvailability.OPEN]


def test_reappearance_confirms_the_posting_open_again(reference_time: datetime) -> None:
    env = _Env()
    env.sync(_batch(reference_time, ("101", "102")))
    env.sync(_batch(reference_time + timedelta(hours=1), ("101",)))
    back_at = reference_time + timedelta(hours=2)

    env.sync(_batch(back_at, ("101", "102")))

    posting = env.posting("102")
    assert posting.availability is JobAvailability.OPEN
    assert posting.last_confirmed_open_at == back_at
    assert env.history("102") == [
        JobAvailability.OPEN,
        JobAvailability.POSSIBLY_CLOSED,
        JobAvailability.OPEN,
    ]


def test_other_sources_and_closed_postings_are_untouched(reference_time: datetime) -> None:
    env = _Env()
    env.sync(_batch(reference_time, ("101",), source_id="greenhouse-outra-ficticia"))
    env.sync(_batch(reference_time, ("102",)))
    closed = _record("103").model_copy(update={"content": _content(JobAvailability.CLOSED)})
    env.sync(
        _batch(reference_time, ("102",)).model_copy(
            update={"records": (_record("102"), closed), "total_reported": 2}
        )
    )

    result = env.sync(_batch(reference_time + timedelta(hours=1), ()))

    assert result.absent_count == 1
    assert env.posting("101", "greenhouse-outra-ficticia").availability is JobAvailability.OPEN
    assert env.posting("102").availability is JobAvailability.POSSIBLY_CLOSED
    assert env.posting("103").availability is JobAvailability.CLOSED


class _FlakyAbsenceCatalog(CatalogService):
    def __init__(self, factory: InMemoryCatalogUnitOfWorkFactory) -> None:
        super().__init__(factory)
        self.failures = 1

    def mark_public_job_absent(self, command: MarkPublicJobAbsentCommand) -> bool:
        if self.failures:
            self.failures -= 1
            raise CatalogPersistenceError("falha transitoria ficticia")
        return super().mark_public_job_absent(command)


def test_transient_absence_failure_is_retryable_and_replay_records_it(
    reference_time: datetime,
) -> None:
    env = _Env()
    env.sync(_batch(reference_time, ("101", "102")))
    flaky = _FlakyAbsenceCatalog(env.factory)
    listed_at = reference_time + timedelta(hours=1)
    remote = _batch(listed_at, ("101",))

    failed = PublicSourceSyncService(_NoConnector(), flaky).import_batch(remote)
    replayed = PublicSourceSyncService(_NoConnector(), flaky).import_batch(
        remote.model_copy(update={"served_from_cache": True, "cache_stored_at": listed_at})
    )

    assert failed.absent_count == 0
    assert failed.errors == ()
    assert [(item.original_id, item.code, item.retryable) for item in failed.absence_errors] == [
        ("102", "catalog_absence_failed", True)
    ]
    assert replayed.absent_count == 1
    assert replayed.absence_errors == ()
    assert env.posting("102").last_observed_at == listed_at

"""Worker tests covering cache provenance and source failure isolation."""

import asyncio
import time
from dataclasses import replace
from datetime import datetime, timedelta
from uuid import UUID

import pytest
from pydantic import AnyHttpUrl, AwareDatetime

from job_hunter.application.catalog import CatalogService, MarkPublicJobAbsentCommand
from job_hunter.application.catalog_errors import CatalogPersistenceError
from job_hunter.application.operational_errors import OperationalLeaseLostError
from job_hunter.application.operations import (
    ClaimSourceSyncCommand,
    RetainSourceBatchCommand,
    SourceOperationsService,
)
from job_hunter.application.public_sources import (
    PublicCollectionBatch,
    PublicJobRecord,
    PublicSourceConnectorError,
    PublicSourceSyncService,
)
from job_hunter.application.source_worker import (
    PublicSourceJobWorker,
    PublicSourceRuntime,
    PublicSourceScheduler,
    SourceWorkerRunStatus,
)
from job_hunter.domain.catalog import CatalogScope, SourcePostingContent
from job_hunter.domain.enums import JobAvailability, SourceAccessMethod
from job_hunter.infrastructure.catalog_memory_uow import (
    InMemoryCatalogUnitOfWorkFactory,
)
from job_hunter.infrastructure.operational_memory_uow import (
    InMemoryOperationalUnitOfWorkFactory,
)


class _MutableClock:
    def __init__(self, current: datetime) -> None:
        self.current = current

    def __call__(self) -> datetime:
        return self.current


class _FictitiousConnector:
    def __init__(
        self,
        source_id: str,
        *,
        failure: PublicSourceConnectorError | None = None,
        delay_seconds: float = 0.0,
    ) -> None:
        self.source_id = source_id
        self.failure = failure
        self.delay_seconds = delay_seconds
        self.calls = 0

    async def collect(self, *, retrieved_at: AwareDatetime) -> PublicCollectionBatch:
        self.calls += 1
        if self.delay_seconds:
            await asyncio.sleep(self.delay_seconds)
        if self.failure is not None:
            raise self.failure
        return PublicCollectionBatch(
            source_id=self.source_id,
            retrieved_at=retrieved_at,
            source_reference=f"https://{self.source_id}.example.test/api",
            ingestion_method=SourceAccessMethod.OFFICIAL_API,
            adapter_version="fictitious-1",
            schema_version="1",
            response_sha256="a" * 64,
            total_reported=1,
            complete_listing=True,
            records=(
                PublicJobRecord(
                    original_id="job-1",
                    original_url=AnyHttpUrl(f"https://{self.source_id}.example.test/jobs/1"),
                    payload_sha256="b" * 64,
                    artifact_sha256="c" * 64,
                    content=SourcePostingContent(
                        availability=JobAvailability.OPEN,
                        title="Backend Engineer Ficticio",
                        company="Empresa Ficticia",
                        description="Descricao inteiramente ficticia.",
                    ),
                ),
            ),
        )


def _runtime(
    source_id: str,
    connector: _FictitiousConnector,
    *,
    cache_ttl_seconds: int = 120,
) -> PublicSourceRuntime:
    suffix = "1" if source_id.endswith("a") else "2"
    return PublicSourceRuntime(
        source_id=source_id,
        source_config_sha256=suffix * 64,
        cache_key=("d" if suffix == "1" else "e") * 64,
        cache_ttl_seconds=cache_ttl_seconds,
        poll_interval_seconds=60,
        max_attempts=3,
        base_backoff_seconds=10,
        max_backoff_seconds=60,
        jitter_seconds=0,
        lease_seconds=30,
        connector=connector,
    )


def test_cache_hit_does_not_simulate_remote_success(
    reference_time: datetime,
) -> None:
    operations_factory = InMemoryOperationalUnitOfWorkFactory()
    operations = SourceOperationsService(operations_factory)
    catalog_factory = InMemoryCatalogUnitOfWorkFactory()
    connector = _FictitiousConnector("source-a")
    runtime = _runtime("source-a", connector)
    clock = _MutableClock(reference_time)
    scheduler = PublicSourceScheduler(operations)
    worker = PublicSourceJobWorker(
        operations,
        CatalogService(catalog_factory),
        runtime,
        clock=clock,
    )

    scheduler.schedule(runtime, scheduled_at=clock.current)
    first = asyncio.run(worker.run_once(worker_id="worker-a"))
    first_state = operations_factory.states.get(runtime.source_id)
    assert first.status is SourceWorkerRunStatus.SUCCEEDED
    assert first.remote_requested
    assert connector.calls == 1
    assert first_state is not None
    scope = CatalogScope.shared()
    (first_posting,) = catalog_factory.catalog_repository.list_postings(scope)
    assert first_posting.last_confirmed_open_at == reference_time

    clock.current += timedelta(seconds=60)
    scheduler.schedule(runtime, scheduled_at=clock.current)
    second = asyncio.run(worker.run_once(worker_id="worker-a"))
    second_state = operations_factory.states.get(runtime.source_id)

    assert second.status is SourceWorkerRunStatus.SUCCEEDED
    assert second.served_from_cache
    assert not second.remote_requested
    assert second.unchanged_count == 1
    assert connector.calls == 1
    assert second_state is not None
    assert second_state.last_remote_success_at == first_state.last_remote_success_at
    assert second_state.last_cache_hit_at == clock.current
    assert catalog_factory.catalog_repository.list_postings(scope) == [first_posting]

    clock.current += timedelta(seconds=60)
    scheduler.schedule(runtime, scheduled_at=clock.current)
    third = asyncio.run(worker.run_once(worker_id="worker-a"))

    assert third.status is SourceWorkerRunStatus.SUCCEEDED
    assert third.remote_requested
    assert third.unchanged_count == 1
    assert connector.calls == 2
    (refreshed_posting,) = catalog_factory.catalog_repository.list_postings(scope)
    assert refreshed_posting.last_confirmed_open_at == clock.current
    assert refreshed_posting.last_observed_at == clock.current
    assert refreshed_posting.current_observation_id == first_posting.current_observation_id


def test_one_source_failure_does_not_block_an_independent_source(
    reference_time: datetime,
) -> None:
    operations = SourceOperationsService(InMemoryOperationalUnitOfWorkFactory())
    catalog_service = CatalogService(InMemoryCatalogUnitOfWorkFactory())
    failing_connector = _FictitiousConnector(
        "source-a",
        failure=PublicSourceConnectorError(
            "fictitious temporary outage",
            code="network_error",
            retryable=True,
        ),
    )
    healthy_connector = _FictitiousConnector("source-b")
    failing_runtime = _runtime("source-a", failing_connector)
    healthy_runtime = _runtime("source-b", healthy_connector)
    scheduler = PublicSourceScheduler(operations)
    for runtime in (failing_runtime, healthy_runtime):
        scheduler.schedule(runtime, scheduled_at=reference_time)

    failed = asyncio.run(
        PublicSourceJobWorker(
            operations,
            catalog_service,
            failing_runtime,
            clock=lambda: reference_time,
        ).run_once(worker_id="worker-a")
    )
    succeeded = asyncio.run(
        PublicSourceJobWorker(
            operations,
            catalog_service,
            healthy_runtime,
            clock=lambda: reference_time,
        ).run_once(worker_id="worker-b")
    )

    assert failed.status is SourceWorkerRunStatus.RETRY_SCHEDULED
    assert failed.error_code == "network_error"
    assert succeeded.status is SourceWorkerRunStatus.SUCCEEDED
    assert healthy_connector.calls == 1


class _FlakyAbsenceCatalog(CatalogService):
    """Fails the first absence write transiently (ADR-0027, decision 4)."""

    def __init__(self, factory: InMemoryCatalogUnitOfWorkFactory) -> None:
        super().__init__(factory)
        self.failures = 1

    def mark_public_job_absent(self, command: MarkPublicJobAbsentCommand) -> bool:
        if self.failures:
            self.failures -= 1
            raise CatalogPersistenceError("falha transitoria ficticia")
        return super().mark_public_job_absent(command)


@pytest.mark.parametrize(
    ("cache_ttl_seconds", "retry_delay_seconds"),
    [(120, 10), (0, 10), (5, 10)],
    ids=["cache-alive", "cache-disabled", "cache-expired-before-retry"],
)
def test_transient_absence_failure_retries_from_the_job_retained_listing(
    reference_time: datetime,
    cache_ttl_seconds: int,
    retry_delay_seconds: int,
) -> None:
    operations_factory = InMemoryOperationalUnitOfWorkFactory()
    operations = SourceOperationsService(operations_factory)
    catalog_factory = InMemoryCatalogUnitOfWorkFactory()
    old_record = PublicJobRecord(
        original_id="job-0",
        original_url=AnyHttpUrl("https://source-a.example.test/jobs/0"),
        payload_sha256="f" * 64,
        artifact_sha256="f" * 64,
        content=SourcePostingContent(
            availability=JobAvailability.OPEN,
            title="Vaga Antiga Ficticia",
            company="Empresa Ficticia",
            description="Descricao inteiramente ficticia.",
        ),
    )
    connector = _FictitiousConnector("source-a")
    previous = asyncio.run(connector.collect(retrieved_at=reference_time - timedelta(hours=1)))
    PublicSourceSyncService(connector, CatalogService(catalog_factory)).import_batch(
        previous.model_copy(update={"records": (old_record,), "response_sha256": "9" * 64})
    )
    connector.calls = 0
    runtime = _runtime("source-a", connector, cache_ttl_seconds=cache_ttl_seconds)
    clock = _MutableClock(reference_time)
    worker = PublicSourceJobWorker(
        operations,
        _FlakyAbsenceCatalog(catalog_factory),
        runtime,
        clock=clock,
    )
    PublicSourceScheduler(operations).schedule(runtime, scheduled_at=clock.current)

    first = asyncio.run(worker.run_once(worker_id="worker-a"))
    assert first.job_id is not None
    retained = operations_factory.retained_batches.get(UUID(first.job_id))
    assert retained is not None
    clock.current += timedelta(seconds=retry_delay_seconds)
    operations.purge_expired_cache(clock.current)
    retried = asyncio.run(worker.run_once(worker_id="worker-a"))

    assert first.status is SourceWorkerRunStatus.RETRY_SCHEDULED
    assert first.error_code == "retryable_import_failure"
    assert first.absent_count == 0
    assert retried.status is SourceWorkerRunStatus.SUCCEEDED
    assert retried.served_from_cache
    assert not retried.remote_requested
    assert retried.absent_count == 1
    assert connector.calls == 1
    absent = catalog_factory.catalog_repository.get_posting_by_identity(
        CatalogScope.shared(), "source-a", "job-0"
    )
    assert absent is not None
    assert absent.availability is JobAvailability.POSSIBLY_CLOSED
    assert absent.last_observed_at == reference_time
    assert absent.last_confirmed_open_at == reference_time - timedelta(hours=1)
    state = operations_factory.states.get(runtime.source_id)
    assert state is not None
    # The replayed change is dated by the remote success that obtained it.
    assert state.last_remote_success_at == reference_time
    assert state.last_data_change_at == reference_time
    assert state.last_cache_hit_at == clock.current
    # The job reached a terminal state, so its retained listing is discarded.
    assert operations_factory.retained_batches.get(UUID(first.job_id)) is None


def test_retained_listing_is_discarded_when_the_job_fails_terminally(
    reference_time: datetime,
) -> None:
    operations_factory = InMemoryOperationalUnitOfWorkFactory()
    operations = SourceOperationsService(operations_factory)
    catalog_factory = InMemoryCatalogUnitOfWorkFactory()
    connector = _FictitiousConnector("source-a")
    runtime = replace(_runtime("source-a", connector, cache_ttl_seconds=0), max_attempts=1)
    clock = _MutableClock(reference_time)
    PublicSourceScheduler(operations).schedule(runtime, scheduled_at=clock.current)
    old = PublicJobRecord(
        original_id="job-0",
        original_url=AnyHttpUrl("https://source-a.example.test/jobs/0"),
        payload_sha256="f" * 64,
        artifact_sha256="f" * 64,
        content=SourcePostingContent(
            availability=JobAvailability.OPEN,
            title="Vaga Antiga Ficticia",
            company="Empresa Ficticia",
            description="Descricao inteiramente ficticia.",
        ),
    )
    seed = asyncio.run(connector.collect(retrieved_at=reference_time - timedelta(hours=1)))
    PublicSourceSyncService(connector, CatalogService(catalog_factory)).import_batch(
        seed.model_copy(update={"records": (old,), "response_sha256": "9" * 64})
    )

    result = asyncio.run(
        PublicSourceJobWorker(
            operations, _FlakyAbsenceCatalog(catalog_factory), runtime, clock=clock
        ).run_once(worker_id="worker-a")
    )

    assert result.status is SourceWorkerRunStatus.FAILED
    assert result.job_id is not None
    assert operations_factory.retained_batches.get(UUID(result.job_id)) is None


class _NoAbsenceCatalog(CatalogService):
    """Catalog that infers no absence, so a first job can only fill the cache."""

    def list_absent_public_jobs(
        self, source_id: str, present_original_ids: frozenset[str]
    ) -> list[str]:
        return []


def _seed_old_posting(
    connector: _FictitiousConnector,
    catalog_factory: InMemoryCatalogUnitOfWorkFactory,
    reference_time: datetime,
) -> None:
    old = PublicJobRecord(
        original_id="job-0",
        original_url=AnyHttpUrl("https://source-a.example.test/jobs/0"),
        payload_sha256="f" * 64,
        artifact_sha256="f" * 64,
        content=SourcePostingContent(
            availability=JobAvailability.OPEN,
            title="Vaga Antiga Ficticia",
            company="Empresa Ficticia",
            description="Descricao inteiramente ficticia.",
        ),
    )
    seed = asyncio.run(connector.collect(retrieved_at=reference_time - timedelta(hours=1)))
    PublicSourceSyncService(connector, CatalogService(catalog_factory)).import_batch(
        seed.model_copy(update={"records": (old,), "response_sha256": "9" * 64})
    )
    connector.calls = 0


def test_job_started_from_the_cache_retains_the_original_remote_listing(
    reference_time: datetime,
) -> None:
    operations_factory = InMemoryOperationalUnitOfWorkFactory()
    operations = SourceOperationsService(operations_factory)
    catalog_factory = InMemoryCatalogUnitOfWorkFactory()
    connector = _FictitiousConnector("source-a")
    _seed_old_posting(connector, catalog_factory, reference_time)
    runtime = _runtime("source-a", connector, cache_ttl_seconds=120)
    clock = _MutableClock(reference_time)
    scheduler = PublicSourceScheduler(operations)
    scheduler.schedule(runtime, scheduled_at=clock.current)
    filled = asyncio.run(
        PublicSourceJobWorker(
            operations, _NoAbsenceCatalog(catalog_factory), runtime, clock=clock
        ).run_once(worker_id="worker-a")
    )
    clock.current += timedelta(seconds=60)
    scheduler.schedule(runtime, scheduled_at=clock.current)
    worker = PublicSourceJobWorker(
        operations, _FlakyAbsenceCatalog(catalog_factory), runtime, clock=clock
    )

    first = asyncio.run(worker.run_once(worker_id="worker-a"))
    clock.current += timedelta(seconds=130)
    operations.purge_expired_cache(clock.current)
    connector.failure = PublicSourceConnectorError("a fonte mudou")
    retried = asyncio.run(worker.run_once(worker_id="worker-a"))

    assert filled.status is SourceWorkerRunStatus.SUCCEEDED
    assert first.served_from_cache
    assert first.status is SourceWorkerRunStatus.RETRY_SCHEDULED
    assert retried.status is SourceWorkerRunStatus.SUCCEEDED
    assert retried.absent_count == 1
    assert connector.calls == 1
    absent = catalog_factory.catalog_repository.get_posting_by_identity(
        CatalogScope.shared(), "source-a", "job-0"
    )
    assert absent is not None
    assert absent.availability is JobAvailability.POSSIBLY_CLOSED
    assert absent.last_observed_at == reference_time


def _claim(operations: SourceOperationsService, worker_id: str, at: datetime) -> tuple[UUID, UUID]:
    claimed = operations.claim(
        ClaimSourceSyncCommand(source_id="source-a", worker_id=worker_id, claimed_at=at)
    )
    assert claimed is not None
    return claimed.job.job_id, claimed.attempt.attempt_id


def _listing(connector: _FictitiousConnector, at: datetime) -> PublicCollectionBatch:
    return asyncio.run(connector.collect(retrieved_at=at))


def test_stale_worker_cannot_retain_after_terminal_recovery(reference_time: datetime) -> None:
    operations_factory = InMemoryOperationalUnitOfWorkFactory()
    operations = SourceOperationsService(operations_factory)
    connector = _FictitiousConnector("source-a")
    runtime = replace(_runtime("source-a", connector), max_attempts=1)
    PublicSourceScheduler(operations).schedule(runtime, scheduled_at=reference_time)
    job_id, attempt_id = _claim(operations, "worker-a", reference_time)
    later = reference_time + timedelta(seconds=31)
    operations.recover_expired_leases("source-a", later)

    with pytest.raises(OperationalLeaseLostError):
        operations.retain_batch(
            RetainSourceBatchCommand(
                job_id=job_id,
                attempt_id=attempt_id,
                worker_id="worker-a",
                retained_at=later,
                batch=_listing(connector, reference_time),
            )
        )

    assert operations_factory.retained_batches.get(job_id) is None


def test_stale_worker_cannot_overwrite_the_listing_of_a_later_attempt(
    reference_time: datetime,
) -> None:
    operations_factory = InMemoryOperationalUnitOfWorkFactory()
    operations = SourceOperationsService(operations_factory)
    connector = _FictitiousConnector("source-a")
    runtime = _runtime("source-a", connector)
    PublicSourceScheduler(operations).schedule(runtime, scheduled_at=reference_time)
    job_id, stale_attempt = _claim(operations, "worker-a", reference_time)
    recovered_at = reference_time + timedelta(seconds=31)
    operations.recover_expired_leases("source-a", recovered_at)
    retry_at = recovered_at + timedelta(seconds=10)
    _, live_attempt = _claim(operations, "worker-b", retry_at)
    live = _listing(connector, retry_at)
    operations.retain_batch(
        RetainSourceBatchCommand(
            job_id=job_id,
            attempt_id=live_attempt,
            worker_id="worker-b",
            retained_at=retry_at,
            batch=live,
        )
    )

    with pytest.raises(OperationalLeaseLostError):
        operations.retain_batch(
            RetainSourceBatchCommand(
                job_id=job_id,
                attempt_id=stale_attempt,
                worker_id="worker-a",
                retained_at=retry_at,
                batch=_listing(connector, reference_time),
            )
        )

    retained = operations_factory.retained_batches.get(job_id)
    assert retained is not None
    assert retained.batch == live


class _SlowLookupOperations(SourceOperationsService):
    """Time passes between the claim and the collection (slow cache lookup)."""

    def __init__(
        self,
        factory: InMemoryOperationalUnitOfWorkFactory,
        clock: _MutableClock,
        advance: timedelta,
    ) -> None:
        super().__init__(factory)
        self._clock = clock
        self._advance = advance

    def get_cached_batch(self, cache_key: str, now: AwareDatetime) -> PublicCollectionBatch | None:
        self._clock.current += self._advance
        return super().get_cached_batch(cache_key, now)


def _deadline_setup(
    reference_time: datetime, advance: timedelta, delay_seconds: float
) -> tuple[PublicSourceJobWorker, _FictitiousConnector, InMemoryOperationalUnitOfWorkFactory]:
    factory = InMemoryOperationalUnitOfWorkFactory()
    clock = _MutableClock(reference_time)
    operations = _SlowLookupOperations(factory, clock, advance)
    connector = _FictitiousConnector("source-a", delay_seconds=delay_seconds)
    runtime = _runtime("source-a", connector, cache_ttl_seconds=0)
    PublicSourceScheduler(operations).schedule(runtime, scheduled_at=clock.current)
    worker = PublicSourceJobWorker(
        operations, CatalogService(InMemoryCatalogUnitOfWorkFactory()), runtime, clock=clock
    )
    return worker, connector, factory


def test_collection_never_starts_after_the_lease_cutoff(reference_time: datetime) -> None:
    """The cutoff is anchored on the claimed lease, not on the collection start."""

    # lease 30 s: cutoff at claim + 15 s; the lookup already took 18 s.
    worker, connector, factory = _deadline_setup(reference_time, timedelta(seconds=18), 0.0)

    result = asyncio.run(worker.run_once(worker_id="worker-a"))

    assert result.status is SourceWorkerRunStatus.RETRY_SCHEDULED
    assert result.error_code == "collection_deadline_exceeded"
    assert connector.calls == 0
    assert result.job_id is not None
    (attempt,) = factory.attempts.list_for_job(UUID(result.job_id))
    assert not attempt.remote_requested


def test_slow_collection_is_cut_at_the_remaining_lease_budget(reference_time: datetime) -> None:
    # 14.8 s of the 15 s budget are spent before collecting; the source is slow.
    worker, connector, _ = _deadline_setup(
        reference_time, timedelta(seconds=14, milliseconds=800), 5.0
    )
    started = time.monotonic()

    result = asyncio.run(worker.run_once(worker_id="worker-a"))

    assert time.monotonic() - started < 2.0
    assert result.status is SourceWorkerRunStatus.RETRY_SCHEDULED
    assert result.error_code == "collection_deadline_exceeded"
    assert connector.calls == 1

"""Unit tests for source scheduling, leases, retries and recreatable cache."""

from datetime import datetime, timedelta

from pydantic import AnyHttpUrl

from job_hunter.application.operations import (
    ClaimSourceSyncCommand,
    CompleteSourceSyncCommand,
    ScheduleSourceSyncCommand,
    SourceOperationsService,
)
from job_hunter.application.public_sources import (
    PublicCollectionBatch,
    PublicJobRecord,
)
from job_hunter.domain.catalog import SourcePostingContent
from job_hunter.domain.enums import JobAvailability, SourceAccessMethod
from job_hunter.domain.operations import SyncAttemptOutcome, SyncJobStatus
from job_hunter.infrastructure.operational_memory_uow import (
    InMemoryOperationalUnitOfWorkFactory,
)


def _schedule_command(
    reference_time: datetime,
    *,
    source_id: str = "source-fictitious",
    max_attempts: int = 3,
) -> ScheduleSourceSyncCommand:
    return ScheduleSourceSyncCommand(
        source_id=source_id,
        source_config_sha256="a" * 64,
        scheduled_at=reference_time,
        poll_interval_seconds=60,
        max_attempts=max_attempts,
        base_backoff_seconds=10,
        max_backoff_seconds=60,
        jitter_seconds=0,
        lease_seconds=30,
    )


def _batch(reference_time: datetime) -> PublicCollectionBatch:
    return PublicCollectionBatch(
        source_id="source-fictitious",
        retrieved_at=reference_time,
        source_reference="https://jobs.example.test/public-api",
        ingestion_method=SourceAccessMethod.OFFICIAL_API,
        adapter_version="fictitious-1",
        schema_version="1",
        response_sha256="b" * 64,
        total_reported=1,
        records=(
            PublicJobRecord(
                original_id="job-1",
                original_url=AnyHttpUrl("https://jobs.example.test/jobs/1"),
                payload_sha256="c" * 64,
                artifact_sha256="d" * 64,
                content=SourcePostingContent(
                    availability=JobAvailability.OPEN,
                    title="Backend Engineer Ficticio",
                    company="Empresa Ficticia",
                    description="Descricao inteiramente ficticia.",
                ),
            ),
        ),
    )


def test_schedule_and_claim_are_idempotent(
    reference_time: datetime,
) -> None:
    factory = InMemoryOperationalUnitOfWorkFactory()
    service = SourceOperationsService(factory)
    command = _schedule_command(reference_time)

    first = service.schedule(command)
    repeated = service.schedule(command)
    claimed = service.claim(
        ClaimSourceSyncCommand(
            source_id=command.source_id,
            worker_id="worker-fictitious-a",
            claimed_at=reference_time,
        )
    )
    competing = service.claim(
        ClaimSourceSyncCommand(
            source_id=command.source_id,
            worker_id="worker-fictitious-b",
            claimed_at=reference_time,
        )
    )

    assert first.created
    assert repeated.job == first.job
    assert not repeated.created
    assert claimed is not None
    assert claimed.job.status is SyncJobStatus.RUNNING
    assert claimed.job.lease_owner == "worker-fictitious-a"
    assert claimed.attempt.attempt_number == 1
    assert competing is None


def test_schedule_coalesces_later_slot_while_source_job_is_active(
    reference_time: datetime,
) -> None:
    factory = InMemoryOperationalUnitOfWorkFactory()
    service = SourceOperationsService(factory)

    first = service.schedule(_schedule_command(reference_time))
    later = service.schedule(_schedule_command(reference_time + timedelta(seconds=60)))

    assert first.created
    assert first.job is not None
    assert later.due
    assert not later.created
    assert later.job == first.job


def test_retry_uses_backoff_and_remote_success_is_recorded_separately(
    reference_time: datetime,
) -> None:
    factory = InMemoryOperationalUnitOfWorkFactory()
    service = SourceOperationsService(factory)
    scheduled = service.schedule(_schedule_command(reference_time))
    assert scheduled.job is not None
    claim = service.claim(
        ClaimSourceSyncCommand(
            source_id=scheduled.job.source_id,
            worker_id="worker-fictitious",
            claimed_at=reference_time,
        )
    )
    assert claim is not None
    finished_at = reference_time + timedelta(seconds=1)

    completed = service.complete(
        CompleteSourceSyncCommand(
            job_id=claim.job.job_id,
            attempt_id=claim.attempt.attempt_id,
            worker_id="worker-fictitious",
            finished_at=finished_at,
            remote_requested=True,
            remote_succeeded=True,
            served_from_cache=False,
            data_changed=True,
            response_sha256="b" * 64,
            created_count=1,
            error_count=1,
            retryable_failure=True,
            error_code="retryable_import_failure",
            error_message="Fictitious transient persistence failure.",
        )
    )

    assert completed.retry_scheduled
    assert completed.job.status is SyncJobStatus.RETRY_SCHEDULED
    assert completed.job.available_at == finished_at + timedelta(seconds=10)
    assert completed.attempt.outcome is SyncAttemptOutcome.RETRY_SCHEDULED
    assert completed.state.last_remote_success_at == finished_at
    assert completed.state.last_data_change_at == finished_at
    assert completed.state.consecutive_failures == 1
    assert (
        service.claim(
            ClaimSourceSyncCommand(
                source_id=scheduled.job.source_id,
                worker_id="worker-too-early",
                claimed_at=finished_at + timedelta(seconds=9),
            )
        )
        is None
    )


def test_expired_lease_is_audited_and_recovered(
    reference_time: datetime,
) -> None:
    factory = InMemoryOperationalUnitOfWorkFactory()
    service = SourceOperationsService(factory)
    scheduled = service.schedule(_schedule_command(reference_time))
    assert scheduled.job is not None
    claim = service.claim(
        ClaimSourceSyncCommand(
            source_id=scheduled.job.source_id,
            worker_id="worker-fictitious",
            claimed_at=reference_time,
        )
    )
    assert claim is not None

    recovered = service.recover_expired_leases(
        scheduled.job.source_id,
        reference_time + timedelta(seconds=30),
    )

    assert recovered.recovered_job_ids == (scheduled.job.job_id,)
    job = factory.jobs.get(scheduled.job.job_id)
    attempt = factory.attempts.get(claim.attempt.attempt_id)
    state = factory.states.get(scheduled.job.source_id)
    assert job is not None
    assert attempt is not None
    assert state is not None
    assert job.status is SyncJobStatus.RETRY_SCHEDULED
    assert attempt.outcome is SyncAttemptOutcome.LEASE_EXPIRED
    assert state.last_error_code == "lease_expired"


def test_cache_expiration_and_purge_do_not_change_operational_state(
    reference_time: datetime,
) -> None:
    factory = InMemoryOperationalUnitOfWorkFactory()
    service = SourceOperationsService(factory)

    service.put_cached_batch(
        cache_key="e" * 64,
        batch=_batch(reference_time),
        stored_at=reference_time,
        ttl_seconds=60,
    )

    cached = service.get_cached_batch(
        "e" * 64,
        reference_time + timedelta(seconds=30),
    )
    assert cached is not None
    assert cached.served_from_cache
    assert cached.retrieved_at == reference_time
    assert (
        service.get_cached_batch(
            "e" * 64,
            reference_time + timedelta(seconds=60),
        )
        is None
    )
    assert service.purge_expired_cache(reference_time + timedelta(seconds=60)) == 1
    assert factory.states.get("source-fictitious") is None

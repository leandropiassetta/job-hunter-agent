"""PostgreSQL concurrency and persistence tests for source operations."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from sqlalchemy import Engine

from job_hunter.application.operations import (
    ClaimSourceSyncCommand,
    CompleteSourceSyncCommand,
    ScheduleSourceSyncCommand,
    SourceOperationsService,
)
from job_hunter.domain.operations import SyncAttemptOutcome, SyncJobStatus
from job_hunter.infrastructure.database import (
    SqlAlchemyOperationalUnitOfWorkFactory,
)


def _service(engine: Engine) -> SourceOperationsService:
    return SourceOperationsService(SqlAlchemyOperationalUnitOfWorkFactory(engine))


def _schedule(reference_time: datetime) -> ScheduleSourceSyncCommand:
    return ScheduleSourceSyncCommand(
        source_id="source-fictitious",
        source_config_sha256="a" * 64,
        scheduled_at=reference_time,
        poll_interval_seconds=60,
        max_attempts=3,
        base_backoff_seconds=10,
        max_backoff_seconds=60,
        jitter_seconds=0,
        lease_seconds=30,
    )


def test_concurrent_scheduler_and_workers_preserve_single_identity_and_lease(
    postgresql_engine: Engine,
    reference_time: datetime,
) -> None:
    service = _service(postgresql_engine)
    command = _schedule(reference_time)
    with ThreadPoolExecutor(max_workers=2) as executor:
        scheduled = list(executor.map(service.schedule, (command, command)))

    assert sum(result.created for result in scheduled) == 1
    assert len({result.job.job_id for result in scheduled if result.job is not None}) == 1

    claim_commands = (
        ClaimSourceSyncCommand(
            source_id=command.source_id,
            worker_id="worker-a",
            claimed_at=reference_time,
        ),
        ClaimSourceSyncCommand(
            source_id=command.source_id,
            worker_id="worker-b",
            claimed_at=reference_time,
        ),
    )
    with ThreadPoolExecutor(max_workers=2) as executor:
        claims = list(executor.map(service.claim, claim_commands))

    claimed = [claim for claim in claims if claim is not None]
    assert len(claimed) == 1
    assert claimed[0].job.status is SyncJobStatus.RUNNING


def test_concurrent_scheduler_coalesces_different_slots_for_one_source(
    postgresql_engine: Engine,
    reference_time: datetime,
) -> None:
    service = _service(postgresql_engine)
    commands = (
        _schedule(reference_time),
        _schedule(reference_time + timedelta(seconds=60)),
    )

    with ThreadPoolExecutor(max_workers=2) as executor:
        scheduled = list(executor.map(service.schedule, commands))

    assert sum(result.created for result in scheduled) == 1
    assert len({result.job.job_id for result in scheduled if result.job is not None}) == 1


def test_completion_persists_attempt_and_source_checkpoint(
    postgresql_engine: Engine,
    reference_time: datetime,
) -> None:
    service = _service(postgresql_engine)
    scheduled = service.schedule(_schedule(reference_time))
    assert scheduled.job is not None
    claimed = service.claim(
        ClaimSourceSyncCommand(
            source_id=scheduled.job.source_id,
            worker_id="worker-a",
            claimed_at=reference_time,
        )
    )
    assert claimed is not None
    finished_at = reference_time + timedelta(seconds=1)

    completed = service.complete(
        CompleteSourceSyncCommand(
            job_id=claimed.job.job_id,
            attempt_id=claimed.attempt.attempt_id,
            worker_id="worker-a",
            finished_at=finished_at,
            remote_requested=True,
            remote_succeeded=True,
            served_from_cache=False,
            data_changed=True,
            response_sha256="b" * 64,
            created_count=2,
        )
    )

    assert completed.job.status is SyncJobStatus.SUCCEEDED
    assert completed.attempt.outcome is SyncAttemptOutcome.REMOTE_SUCCESS
    assert completed.state.last_remote_success_at == finished_at
    factory = SqlAlchemyOperationalUnitOfWorkFactory(postgresql_engine)
    with factory() as unit_of_work:
        assert unit_of_work.jobs.get(completed.job.job_id) == completed.job
        assert unit_of_work.attempts.list_for_job(completed.job.job_id) == [completed.attempt]
        assert unit_of_work.states.get(completed.job.source_id) == completed.state


def test_postgresql_recovers_expired_worker_lease(
    postgresql_engine: Engine,
    reference_time: datetime,
) -> None:
    service = _service(postgresql_engine)
    scheduled = service.schedule(_schedule(reference_time))
    assert scheduled.job is not None
    claim = service.claim(
        ClaimSourceSyncCommand(
            source_id=scheduled.job.source_id,
            worker_id="worker-a",
            claimed_at=reference_time,
        )
    )
    assert claim is not None

    result = service.recover_expired_leases(
        scheduled.job.source_id,
        reference_time + timedelta(seconds=30),
    )

    assert result.recovered_job_ids == (scheduled.job.job_id,)
    factory = SqlAlchemyOperationalUnitOfWorkFactory(postgresql_engine)
    with factory() as unit_of_work:
        attempt = unit_of_work.attempts.get(claim.attempt.attempt_id)
        job = unit_of_work.jobs.get(scheduled.job.job_id)
        assert attempt is not None
        assert job is not None
        assert attempt.outcome is SyncAttemptOutcome.LEASE_EXPIRED
        assert job.status is SyncJobStatus.RETRY_SCHEDULED

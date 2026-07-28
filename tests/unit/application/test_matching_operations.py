"""Operational queue tests for deterministic matching re-evaluation."""

from datetime import datetime, timedelta
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from job_hunter.application.matching_operations import (
    ClaimMatchReevaluationCommand,
    CompleteMatchReevaluationCommand,
    MatchReevaluationOperationsService,
    ScheduleMatchReevaluationCommand,
)
from job_hunter.domain.catalog import CatalogScope
from job_hunter.domain.matching import MatchInvalidationCause
from job_hunter.domain.matching_operations import MatchReevaluationAttemptOutcome
from job_hunter.domain.operations import OperationalJobStatus
from job_hunter.infrastructure.operational_memory_uow import (
    InMemoryOperationalUnitOfWorkFactory,
)


def _schedule_command(
    reference_time: datetime,
    *,
    user_id: UUID | None = None,
    opportunity_id: UUID | None = None,
    dependency_sha256: str = "a" * 64,
    max_attempts: int = 3,
) -> ScheduleMatchReevaluationCommand:
    effective_user_id = user_id or uuid4()
    return ScheduleMatchReevaluationCommand(
        match_id=uuid4(),
        user_id=effective_user_id,
        opportunity_id=opportunity_id or uuid4(),
        opportunity_scope=CatalogScope.private(effective_user_id),
        previous_evaluation_id=uuid4(),
        expected_dependency_sha256=dependency_sha256,
        causes=(MatchInvalidationCause.RESUME_VERSION_CHANGED,),
        scheduled_at=reference_time,
        max_attempts=max_attempts,
        base_backoff_seconds=10,
        max_backoff_seconds=60,
        jitter_seconds=0,
        lease_seconds=30,
    )


def test_schedule_is_idempotent_and_coalesces_new_snapshot(
    reference_time: datetime,
) -> None:
    service = MatchReevaluationOperationsService(InMemoryOperationalUnitOfWorkFactory())
    command = _schedule_command(reference_time)

    first = service.schedule(command)
    repeated = service.schedule(command)
    newer = service.schedule(
        command.model_copy(
            update={
                "expected_dependency_sha256": "b" * 64,
                "scheduled_at": reference_time + timedelta(seconds=1),
            }
        )
    )

    assert first.created
    assert not repeated.created
    assert repeated.job == first.job
    assert not newer.created
    assert newer.job == first.job


def test_retry_uses_backoff_and_preserves_attempt_audit(
    reference_time: datetime,
) -> None:
    factory = InMemoryOperationalUnitOfWorkFactory()
    service = MatchReevaluationOperationsService(factory)
    scheduled = service.schedule(_schedule_command(reference_time))
    claimed = service.claim(
        ClaimMatchReevaluationCommand(
            worker_id="matching-worker-fictitious",
            claimed_at=reference_time,
        )
    )
    assert claimed is not None
    finished_at = reference_time + timedelta(seconds=1)

    completed = service.complete(
        CompleteMatchReevaluationCommand(
            job_id=scheduled.job.job_id,
            attempt_id=claimed.attempt.attempt_id,
            worker_id="matching-worker-fictitious",
            finished_at=finished_at,
            retryable_failure=True,
            error_code="matching_concurrency",
            error_message="Fictitious dependency race.",
        )
    )

    assert completed.retry_scheduled
    assert completed.job.status is OperationalJobStatus.RETRY_SCHEDULED
    assert completed.job.available_at == finished_at + timedelta(seconds=10)
    assert completed.attempt.outcome is MatchReevaluationAttemptOutcome.RETRY_SCHEDULED
    assert factory.matching_attempts.list_for_job(scheduled.job.job_id) == [completed.attempt]


def test_expired_lease_is_recovered_and_audited(
    reference_time: datetime,
) -> None:
    factory = InMemoryOperationalUnitOfWorkFactory()
    service = MatchReevaluationOperationsService(factory)
    scheduled = service.schedule(_schedule_command(reference_time))
    claimed = service.claim(
        ClaimMatchReevaluationCommand(
            worker_id="matching-worker-fictitious",
            claimed_at=reference_time,
        )
    )
    assert claimed is not None

    recovered = service.recover_expired_leases(
        reference_time + timedelta(seconds=30),
        user_id=scheduled.job.user_id,
    )
    job = factory.matching_jobs.get(scheduled.job.job_id)
    attempt = factory.matching_attempts.get(claimed.attempt.attempt_id)

    assert recovered.recovered_job_ids == (scheduled.job.job_id,)
    assert job is not None
    assert attempt is not None
    assert job.status is OperationalJobStatus.RETRY_SCHEDULED
    assert attempt.outcome is MatchReevaluationAttemptOutcome.LEASE_EXPIRED


def test_completion_contract_rejects_ambiguous_outcomes(
    reference_time: datetime,
) -> None:
    with pytest.raises(ValidationError, match="already-current"):
        CompleteMatchReevaluationCommand(
            job_id=uuid4(),
            attempt_id=uuid4(),
            worker_id="matching-worker-fictitious",
            finished_at=reference_time,
            already_current=True,
            error_code="invalid",
        )

    with pytest.raises(ValidationError, match="error code"):
        CompleteMatchReevaluationCommand(
            job_id=uuid4(),
            attempt_id=uuid4(),
            worker_id="matching-worker-fictitious",
            finished_at=reference_time,
        )

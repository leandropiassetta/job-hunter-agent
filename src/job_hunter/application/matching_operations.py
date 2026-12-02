"""Transactional queue use cases for deterministic matching re-evaluation."""

from __future__ import annotations

import hashlib
from datetime import timedelta
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import AwareDatetime, ConfigDict, Field, model_validator

from job_hunter.application.operational_errors import (
    OperationalConflictError,
    OperationalLeaseLostError,
)
from job_hunter.application.operational_uow import OperationalUnitOfWorkFactory
from job_hunter.application.operations import operational_retry_delay_seconds
from job_hunter.domain.catalog import CatalogScope
from job_hunter.domain.matching import MatchInvalidationCause
from job_hunter.domain.matching_operations import (
    MatchReevaluationAttempt,
    MatchReevaluationAttemptOutcome,
    MatchReevaluationJob,
)
from job_hunter.domain.models import DomainModel
from job_hunter.domain.operations import OperationalJobStatus


class ImmutableMatchingOperation(DomainModel):
    model_config = ConfigDict(frozen=True)


class ScheduleMatchReevaluationCommand(ImmutableMatchingOperation):
    match_id: UUID
    user_id: UUID
    opportunity_id: UUID
    opportunity_scope: CatalogScope
    previous_evaluation_id: UUID | None
    expected_dependency_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    causes: tuple[MatchInvalidationCause, ...] = Field(min_length=1)
    scheduled_at: AwareDatetime
    max_attempts: int = Field(ge=1, le=10)
    base_backoff_seconds: int = Field(ge=1, le=3600)
    max_backoff_seconds: int = Field(ge=1, le=86_400)
    jitter_seconds: int = Field(ge=0, le=300)
    lease_seconds: int = Field(ge=30, le=3600)


class ScheduleMatchReevaluationResult(ImmutableMatchingOperation):
    job: MatchReevaluationJob
    created: bool


class ClaimMatchReevaluationCommand(ImmutableMatchingOperation):
    worker_id: str = Field(min_length=1, max_length=200)
    claimed_at: AwareDatetime
    user_id: UUID | None = None


class ClaimedMatchReevaluation(ImmutableMatchingOperation):
    job: MatchReevaluationJob
    attempt: MatchReevaluationAttempt


class CompleteMatchReevaluationCommand(ImmutableMatchingOperation):
    job_id: UUID
    attempt_id: UUID
    worker_id: str = Field(min_length=1, max_length=200)
    finished_at: AwareDatetime
    actual_dependency_sha256: str | None = Field(
        default=None,
        pattern=r"^[a-f0-9]{64}$",
    )
    actual_causes: tuple[MatchInvalidationCause, ...] = ()
    evaluation_id: UUID | None = None
    evaluation_created: bool = False
    already_current: bool = False
    retryable_failure: bool = False
    error_code: str | None = Field(default=None, max_length=100)
    error_message: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def valid_completion(self) -> CompleteMatchReevaluationCommand:
        successful = self.evaluation_id is not None
        if self.retryable_failure and successful:
            raise ValueError("a retryable failure cannot reference an evaluation")
        if self.already_current and not successful:
            raise ValueError("an already-current completion requires an evaluation")
        if self.evaluation_created and (not successful or self.already_current):
            raise ValueError("only a new evaluation can be marked as created")
        if successful and self.actual_dependency_sha256 is None:
            raise ValueError("a successful completion requires the actual dependency hash")
        if successful and (self.error_code is not None or self.error_message is not None):
            raise ValueError("a successful completion cannot include an error")
        if not successful and self.error_code is None:
            raise ValueError("a failed completion requires an error code")
        return self


class CompleteMatchReevaluationResult(ImmutableMatchingOperation):
    job: MatchReevaluationJob
    attempt: MatchReevaluationAttempt
    retry_scheduled: bool


class RecoverMatchLeasesResult(ImmutableMatchingOperation):
    recovered_job_ids: tuple[UUID, ...]


class MatchReevaluationOperationsService:
    def __init__(self, unit_of_work_factory: OperationalUnitOfWorkFactory) -> None:
        self._unit_of_work_factory = unit_of_work_factory

    def schedule(
        self,
        command: ScheduleMatchReevaluationCommand,
    ) -> ScheduleMatchReevaluationResult:
        idempotency_key = _match_job_idempotency_key(
            command.user_id,
            command.opportunity_id,
            command.expected_dependency_sha256,
        )
        with self._unit_of_work_factory() as unit_of_work:
            unit_of_work.match_jobs.lock_identity(
                command.user_id,
                command.opportunity_id,
            )
            existing = unit_of_work.match_jobs.get_by_idempotency_key(idempotency_key)
            if existing is not None:
                return ScheduleMatchReevaluationResult(job=existing, created=False)
            active = unit_of_work.match_jobs.get_active(
                command.user_id,
                command.opportunity_id,
            )
            if active is not None:
                return ScheduleMatchReevaluationResult(job=active, created=False)
            job = MatchReevaluationJob(
                idempotency_key=idempotency_key,
                match_id=command.match_id,
                user_id=command.user_id,
                opportunity_id=command.opportunity_id,
                opportunity_scope=command.opportunity_scope,
                previous_evaluation_id=command.previous_evaluation_id,
                expected_dependency_sha256=command.expected_dependency_sha256,
                causes=command.causes,
                available_at=command.scheduled_at,
                max_attempts=command.max_attempts,
                base_backoff_seconds=command.base_backoff_seconds,
                max_backoff_seconds=command.max_backoff_seconds,
                jitter_seconds=command.jitter_seconds,
                lease_seconds=command.lease_seconds,
                created_at=command.scheduled_at,
                updated_at=command.scheduled_at,
            )
            unit_of_work.match_jobs.save(job)
            unit_of_work.commit()
            return ScheduleMatchReevaluationResult(job=job, created=True)

    def claim(
        self,
        command: ClaimMatchReevaluationCommand,
    ) -> ClaimedMatchReevaluation | None:
        with self._unit_of_work_factory() as unit_of_work:
            job = unit_of_work.match_jobs.next_available_for_update(
                command.claimed_at,
                user_id=command.user_id,
            )
            if job is None:
                return None
            attempt_number = job.attempt_count + 1
            if attempt_number > job.max_attempts:
                raise OperationalConflictError("available matching job exhausted its attempts")
            attempt = MatchReevaluationAttempt(
                job_id=job.job_id,
                user_id=job.user_id,
                opportunity_id=job.opportunity_id,
                attempt_number=attempt_number,
                worker_id=command.worker_id,
                started_at=command.claimed_at,
            )
            claimed_job = MatchReevaluationJob.model_validate(
                {
                    **job.model_dump(),
                    "status": OperationalJobStatus.RUNNING,
                    "attempt_count": attempt_number,
                    "lease_owner": command.worker_id,
                    "leased_until": command.claimed_at + timedelta(seconds=job.lease_seconds),
                    "active_attempt_id": attempt.attempt_id,
                    "updated_at": command.claimed_at,
                    "last_error_code": None,
                }
            )
            unit_of_work.match_attempts.save(attempt)
            unit_of_work.match_jobs.save(claimed_job)
            unit_of_work.commit()
            return ClaimedMatchReevaluation(job=claimed_job, attempt=attempt)

    def complete(
        self,
        command: CompleteMatchReevaluationCommand,
    ) -> CompleteMatchReevaluationResult:
        with self._unit_of_work_factory() as unit_of_work:
            job = unit_of_work.match_jobs.get_for_update(command.job_id)
            if job is None:
                raise OperationalConflictError("matching re-evaluation job was not found")
            attempt = unit_of_work.match_attempts.get(command.attempt_id)
            self._require_live_lease(job, attempt, command)
            assert attempt is not None

            can_retry = command.retryable_failure and job.attempt_count < job.max_attempts
            successful = (
                not command.retryable_failure
                and command.evaluation_id is not None
                and command.actual_dependency_sha256 is not None
            )
            if can_retry:
                available_at = command.finished_at + timedelta(
                    seconds=operational_retry_delay_seconds(
                        job_id=job.job_id,
                        attempt_count=job.attempt_count,
                        base_backoff_seconds=job.base_backoff_seconds,
                        max_backoff_seconds=job.max_backoff_seconds,
                        jitter_seconds=job.jitter_seconds,
                    )
                )
                status = OperationalJobStatus.RETRY_SCHEDULED
                completed_at = None
                outcome = MatchReevaluationAttemptOutcome.RETRY_SCHEDULED
            elif successful:
                available_at = job.available_at
                status = OperationalJobStatus.SUCCEEDED
                completed_at = command.finished_at
                outcome = (
                    MatchReevaluationAttemptOutcome.ALREADY_CURRENT
                    if command.already_current
                    else MatchReevaluationAttemptOutcome.EVALUATED
                )
            else:
                available_at = job.available_at
                status = OperationalJobStatus.FAILED
                completed_at = command.finished_at
                outcome = MatchReevaluationAttemptOutcome.FAILED

            completed_attempt = MatchReevaluationAttempt.model_validate(
                {
                    **attempt.model_dump(),
                    "finished_at": command.finished_at,
                    "outcome": outcome,
                    "actual_dependency_sha256": command.actual_dependency_sha256,
                    "actual_causes": command.actual_causes,
                    "evaluation_id": command.evaluation_id,
                    "evaluation_created": command.evaluation_created,
                    "error_code": command.error_code,
                    "error_message": command.error_message,
                }
            )
            completed_job = MatchReevaluationJob.model_validate(
                {
                    **job.model_dump(),
                    "status": status,
                    "available_at": available_at,
                    "lease_owner": None,
                    "leased_until": None,
                    "active_attempt_id": None,
                    "updated_at": command.finished_at,
                    "completed_at": completed_at,
                    "last_error_code": command.error_code,
                }
            )
            unit_of_work.match_attempts.save(completed_attempt)
            unit_of_work.match_jobs.save(completed_job)
            unit_of_work.commit()
            return CompleteMatchReevaluationResult(
                job=completed_job,
                attempt=completed_attempt,
                retry_scheduled=can_retry,
            )

    def recover_expired_leases(
        self,
        now: AwareDatetime,
        *,
        user_id: UUID | None,
        limit: int = 100,
    ) -> RecoverMatchLeasesResult:
        recovered: list[UUID] = []
        with self._unit_of_work_factory() as unit_of_work:
            jobs = unit_of_work.match_jobs.expired_leases_for_update(
                now,
                user_id=user_id,
                limit=limit,
            )
            for job in jobs:
                if job.active_attempt_id is None:
                    raise OperationalConflictError("expired matching job has no active attempt")
                attempt = unit_of_work.match_attempts.get(job.active_attempt_id)
                if (
                    attempt is None
                    or attempt.outcome is not MatchReevaluationAttemptOutcome.RUNNING
                ):
                    raise OperationalConflictError(
                        "expired matching job attempt is missing or completed"
                    )
                can_retry = job.attempt_count < job.max_attempts
                available_at = (
                    now
                    + timedelta(
                        seconds=operational_retry_delay_seconds(
                            job_id=job.job_id,
                            attempt_count=job.attempt_count,
                            base_backoff_seconds=job.base_backoff_seconds,
                            max_backoff_seconds=job.max_backoff_seconds,
                            jitter_seconds=job.jitter_seconds,
                        )
                    )
                    if can_retry
                    else job.available_at
                )
                completed_attempt = MatchReevaluationAttempt.model_validate(
                    {
                        **attempt.model_dump(),
                        "finished_at": now,
                        "outcome": MatchReevaluationAttemptOutcome.LEASE_EXPIRED,
                        "error_code": "lease_expired",
                        "error_message": "worker lease expired before matching completion",
                    }
                )
                updated_job = MatchReevaluationJob.model_validate(
                    {
                        **job.model_dump(),
                        "status": (
                            OperationalJobStatus.RETRY_SCHEDULED
                            if can_retry
                            else OperationalJobStatus.FAILED
                        ),
                        "available_at": available_at,
                        "lease_owner": None,
                        "leased_until": None,
                        "active_attempt_id": None,
                        "updated_at": now,
                        "completed_at": None if can_retry else now,
                        "last_error_code": "lease_expired",
                    }
                )
                unit_of_work.match_attempts.save(completed_attempt)
                unit_of_work.match_jobs.save(updated_job)
                recovered.append(job.job_id)
            if recovered:
                unit_of_work.commit()
        return RecoverMatchLeasesResult(recovered_job_ids=tuple(recovered))

    @staticmethod
    def _require_live_lease(
        job: MatchReevaluationJob,
        attempt: MatchReevaluationAttempt | None,
        command: CompleteMatchReevaluationCommand,
    ) -> None:
        if (
            job.status is not OperationalJobStatus.RUNNING
            or job.lease_owner != command.worker_id
            or job.active_attempt_id != command.attempt_id
            or attempt is None
        ):
            raise OperationalLeaseLostError("worker no longer owns this matching job")
        if job.leased_until is None or command.finished_at > job.leased_until:
            raise OperationalLeaseLostError("matching job lease expired before completion")
        if attempt.outcome is not MatchReevaluationAttemptOutcome.RUNNING:
            raise OperationalConflictError("matching attempt was already completed")


def matching_evaluation_request_id(
    user_id: UUID,
    opportunity_id: UUID,
    dependency_sha256: str,
) -> UUID:
    return uuid5(
        NAMESPACE_URL,
        f"job-hunter:matching-evaluation:{user_id}:{opportunity_id}:{dependency_sha256}",
    )


def _match_job_idempotency_key(
    user_id: UUID,
    opportunity_id: UUID,
    dependency_sha256: str,
) -> str:
    return hashlib.sha256(
        f"matching-reevaluation\x1f{user_id}\x1f{opportunity_id}\x1f{dependency_sha256}".encode()
    ).hexdigest()

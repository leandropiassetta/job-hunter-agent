"""One-shot scheduler and worker for deterministic matching re-evaluation."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID

from pydantic import ConfigDict, Field

from job_hunter.application.feed import (
    FeedQuery,
    InitialMatchingCursor,
)
from job_hunter.application.matching import (
    EnsurePendingMatchCommand,
    EvaluateOpportunityCommand,
    MatchingService,
    match_invalidation_causes,
)
from job_hunter.application.matching_errors import (
    MatchingConcurrencyError,
    MatchingConflictError,
    MatchingError,
    MatchingNotFoundError,
    MatchingPersistenceError,
    MatchingReferenceError,
)
from job_hunter.application.matching_invalidation import (
    InspectMatchDependenciesCommand,
    MatchingInvalidationService,
)
from job_hunter.application.matching_operations import (
    ClaimMatchReevaluationCommand,
    CompleteMatchReevaluationCommand,
    MatchReevaluationOperationsService,
    ScheduleMatchReevaluationCommand,
    matching_evaluation_request_id,
)
from job_hunter.application.operational_errors import OperationalError
from job_hunter.config.matching_operations_models import MatchingOperationsConfig
from job_hunter.config.models import BusinessRules
from job_hunter.domain.matching import MatchInvalidationCause
from job_hunter.domain.models import DomainModel


def utc_now() -> datetime:
    return datetime.now(UTC)


class MatchingWorkerRunStatus(StrEnum):
    NO_JOB = "no_job"
    EVALUATED = "evaluated"
    ALREADY_CURRENT = "already_current"
    RETRY_SCHEDULED = "retry_scheduled"
    FAILED = "failed"


class MatchingScheduleError(DomainModel):
    model_config = ConfigDict(frozen=True)

    opportunity_id: UUID
    code: str = Field(min_length=1, max_length=100)


class MatchingScheduleResult(DomainModel):
    model_config = ConfigDict(frozen=True)

    user_id: UUID
    scanned_count: int = Field(ge=0)
    current_count: int = Field(ge=0)
    stale_count: int = Field(ge=0)
    scheduled_count: int = Field(ge=0)
    coalesced_count: int = Field(ge=0)
    unevaluated_count: int = Field(default=0, ge=0)
    errors: tuple[MatchingScheduleError, ...] = ()
    next_cursor: UUID | None = None


class InitialMatchingScheduleResult(DomainModel):
    model_config = ConfigDict(frozen=True)

    user_id: UUID
    scanned_count: int = Field(ge=0)
    scheduled_count: int = Field(ge=0)
    coalesced_count: int = Field(ge=0)
    current_count: int = Field(ge=0)
    errors: tuple[MatchingScheduleError, ...] = ()
    next_cursor: InitialMatchingCursor | None = None


class MatchingWorkerRunResult(DomainModel):
    model_config = ConfigDict(frozen=True)

    status: MatchingWorkerRunStatus
    recovered_leases: int = Field(ge=0)
    job_id: UUID | None = None
    user_id: UUID | None = None
    opportunity_id: UUID | None = None
    attempt_number: int | None = Field(default=None, ge=1)
    evaluation_id: UUID | None = None
    evaluation_created: bool = False
    error_code: str | None = None


class MatchingReevaluationScheduler:
    def __init__(
        self,
        invalidation: MatchingInvalidationService,
        operations: MatchReevaluationOperationsService,
        config: MatchingOperationsConfig,
    ) -> None:
        self._invalidation = invalidation
        self._operations = operations
        self._config = config

    def schedule_user(
        self,
        *,
        user_id: UUID,
        rules: BusinessRules,
        inspected_at: datetime,
        after_opportunity_id: UUID | None = None,
    ) -> MatchingScheduleResult:
        page = self._invalidation.list_user_matches(
            user_id,
            after_opportunity_id=after_opportunity_id,
            limit=self._config.scan_batch_size,
        )
        current_count = 0
        stale_count = 0
        scheduled_count = 0
        coalesced_count = 0
        unevaluated_count = 0
        errors: list[MatchingScheduleError] = []
        for match in page.matches:
            if match.current_evaluation_id is None:
                # ADR-0027: a pending match belongs to initial matching.
                unevaluated_count += 1
                continue
            try:
                decision = self._invalidation.inspect(
                    InspectMatchDependenciesCommand(
                        user_id=user_id,
                        opportunity_id=match.opportunity_id,
                        opportunity_scope=match.opportunity_scope,
                        inspected_at=inspected_at,
                        rules=rules,
                    )
                )
                if not decision.stale:
                    current_count += 1
                    continue
                stale_count += 1
                scheduled = self._operations.schedule(
                    ScheduleMatchReevaluationCommand(
                        match_id=decision.match.match_id,
                        user_id=user_id,
                        opportunity_id=match.opportunity_id,
                        opportunity_scope=match.opportunity_scope,
                        previous_evaluation_id=decision.previous_evaluation.evaluation_id,
                        expected_dependency_sha256=(decision.desired_snapshot.dependency_sha256),
                        causes=decision.causes,
                        scheduled_at=inspected_at,
                        max_attempts=self._config.max_attempts,
                        base_backoff_seconds=self._config.base_backoff_seconds,
                        max_backoff_seconds=self._config.max_backoff_seconds,
                        jitter_seconds=self._config.jitter_seconds,
                        lease_seconds=self._config.lease_seconds,
                    )
                )
                if scheduled.created:
                    scheduled_count += 1
                else:
                    coalesced_count += 1
            except MatchingError as error:
                errors.append(
                    MatchingScheduleError(
                        opportunity_id=match.opportunity_id,
                        code=_matching_error_code(error),
                    )
                )
        return MatchingScheduleResult(
            user_id=user_id,
            scanned_count=len(page.matches),
            current_count=current_count,
            stale_count=stale_count,
            scheduled_count=scheduled_count,
            coalesced_count=coalesced_count,
            unevaluated_count=unevaluated_count,
            errors=tuple(errors),
            next_cursor=page.next_cursor,
        )


class InitialMatchingScheduler:
    """Queue the first evaluation of visible opportunities (ADR-0027, decision 3).

    The query only selects candidates; this use case rebuilds the desired
    dependencies and schedules through the dependency-hash idempotency key, so a
    terminal failure with the same dependencies is not repeated and any changed
    dependency (profile, observations, policy, algorithm or freshness band)
    produces a new job. The quota counts created jobs only.
    """

    def __init__(
        self,
        candidates: FeedQuery,
        invalidation: MatchingInvalidationService,
        matching: MatchingService,
        operations: MatchReevaluationOperationsService,
        config: MatchingOperationsConfig,
    ) -> None:
        self._candidates = candidates
        self._invalidation = invalidation
        self._matching = matching
        self._operations = operations
        self._config = config

    def schedule_user(
        self,
        *,
        user_id: UUID,
        rules: BusinessRules,
        inspected_at: datetime,
        quota: int,
        after: InitialMatchingCursor | None = None,
    ) -> InitialMatchingScheduleResult:
        if quota <= 0:
            return InitialMatchingScheduleResult(
                user_id=user_id,
                scanned_count=0,
                scheduled_count=0,
                coalesced_count=0,
                current_count=0,
                next_cursor=after,
            )
        limit = self._config.scan_batch_size
        page = self._candidates.list_initial_matching_candidates(
            user_id,
            after=after,
            limit=limit,
        )
        scanned = 0
        scheduled_count = 0
        coalesced_count = 0
        current_count = 0
        errors: list[MatchingScheduleError] = []
        for candidate in page:
            if scheduled_count >= quota:
                break
            scanned += 1
            try:
                decision = self._invalidation.inspect_initial(
                    InspectMatchDependenciesCommand(
                        user_id=user_id,
                        opportunity_id=candidate.opportunity_id,
                        opportunity_scope=candidate.opportunity_scope,
                        inspected_at=inspected_at,
                        rules=rules,
                    )
                )
                if decision.current_evaluation is not None:
                    # Evaluated after the query; re-evaluation owns it now.
                    current_count += 1
                    continue
                match = decision.match or self._matching.ensure_pending_match(
                    EnsurePendingMatchCommand(
                        user_id=user_id,
                        opportunity_id=candidate.opportunity_id,
                        opportunity_scope=candidate.opportunity_scope,
                        recorded_at=inspected_at,
                    )
                )
                result = self._operations.schedule(
                    ScheduleMatchReevaluationCommand(
                        match_id=match.match_id,
                        user_id=user_id,
                        opportunity_id=candidate.opportunity_id,
                        opportunity_scope=candidate.opportunity_scope,
                        previous_evaluation_id=None,
                        expected_dependency_sha256=decision.desired_snapshot.dependency_sha256,
                        causes=(MatchInvalidationCause.NOT_EVALUATED,),
                        scheduled_at=inspected_at,
                        max_attempts=self._config.max_attempts,
                        base_backoff_seconds=self._config.base_backoff_seconds,
                        max_backoff_seconds=self._config.max_backoff_seconds,
                        jitter_seconds=self._config.jitter_seconds,
                        lease_seconds=self._config.lease_seconds,
                    )
                )
            except MatchingError as error:
                errors.append(
                    MatchingScheduleError(
                        opportunity_id=candidate.opportunity_id,
                        code=_matching_error_code(error),
                    )
                )
                continue
            if result.created:
                scheduled_count += 1
            else:
                coalesced_count += 1
        next_cursor: InitialMatchingCursor | None = None
        if scanned < len(page) or len(page) == limit:
            next_cursor = page[scanned - 1].cursor if scanned else after
        return InitialMatchingScheduleResult(
            user_id=user_id,
            scanned_count=scanned,
            scheduled_count=scheduled_count,
            coalesced_count=coalesced_count,
            current_count=current_count,
            errors=tuple(errors),
            next_cursor=next_cursor,
        )


class MatchingReevaluationWorker:
    def __init__(
        self,
        invalidation: MatchingInvalidationService,
        matching: MatchingService,
        operations: MatchReevaluationOperationsService,
        rules: BusinessRules,
        *,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._invalidation = invalidation
        self._matching = matching
        self._operations = operations
        self._rules = rules
        self._clock = clock

    def run_once(
        self,
        *,
        worker_id: str,
        user_id: UUID | None,
    ) -> MatchingWorkerRunResult:
        started_at = self._clock()
        recovered = self._operations.recover_expired_leases(
            started_at,
            user_id=user_id,
        )
        claimed = self._operations.claim(
            ClaimMatchReevaluationCommand(
                worker_id=worker_id,
                claimed_at=started_at,
                user_id=user_id,
            )
        )
        if claimed is None:
            return MatchingWorkerRunResult(
                status=MatchingWorkerRunStatus.NO_JOB,
                recovered_leases=len(recovered.recovered_job_ids),
            )

        job = claimed.job
        attempt = claimed.attempt
        actual_dependency_sha256: str | None = None
        actual_causes: tuple[MatchInvalidationCause, ...] = ()
        try:
            inspect_command = InspectMatchDependenciesCommand(
                user_id=job.user_id,
                opportunity_id=job.opportunity_id,
                opportunity_scope=job.opportunity_scope,
                inspected_at=self._clock(),
                rules=self._rules,
            )
            if job.previous_evaluation_id is None:
                # ADR-0027: first evaluation; a concurrent evaluation with the
                # same dependencies (for example a manual one) already serves it.
                initial = self._invalidation.inspect_initial(inspect_command)
                desired = initial.desired_snapshot
                current_evaluation = initial.current_evaluation
                stale = not initial.already_current
                causes = (
                    (MatchInvalidationCause.NOT_EVALUATED,)
                    if initial.current_snapshot is None
                    else match_invalidation_causes(initial.current_snapshot, desired)
                )
            else:
                decision = self._invalidation.inspect(inspect_command)
                desired = decision.desired_snapshot
                current_evaluation = decision.previous_evaluation
                stale = decision.stale
                causes = decision.causes
            actual_dependency_sha256 = desired.dependency_sha256
            actual_causes = causes
            if not stale:
                assert current_evaluation is not None
                return self._complete_success(
                    job_id=job.job_id,
                    attempt_id=attempt.attempt_id,
                    attempt_number=attempt.attempt_number,
                    worker_id=worker_id,
                    dependency_sha256=desired.dependency_sha256,
                    causes=causes,
                    evaluation_id=current_evaluation.evaluation_id,
                    evaluation_created=False,
                    already_current=True,
                    recovered_leases=len(recovered.recovered_job_ids),
                )
            request_id = matching_evaluation_request_id(
                job.user_id,
                job.opportunity_id,
                desired.dependency_sha256,
            )
            evaluated = self._matching.evaluate_opportunity(
                EvaluateOpportunityCommand(
                    evaluation_request_id=request_id,
                    user_id=job.user_id,
                    opportunity_id=job.opportunity_id,
                    opportunity_scope=job.opportunity_scope,
                    evaluated_at=self._clock(),
                    rules=self._rules,
                    expected_dependency_sha256=desired.dependency_sha256,
                )
            )
        except OperationalError:
            raise
        except MatchingError as error:
            return self._complete_failure(
                job_id=job.job_id,
                attempt_id=attempt.attempt_id,
                attempt_number=attempt.attempt_number,
                worker_id=worker_id,
                error_code=_matching_error_code(error),
                retryable=isinstance(
                    error,
                    (MatchingConcurrencyError, MatchingPersistenceError),
                ),
                dependency_sha256=actual_dependency_sha256,
                causes=actual_causes,
                recovered_leases=len(recovered.recovered_job_ids),
            )
        except Exception as error:
            return self._complete_failure(
                job_id=job.job_id,
                attempt_id=attempt.attempt_id,
                attempt_number=attempt.attempt_number,
                worker_id=worker_id,
                error_code=f"worker_{type(error).__name__.casefold()}"[:100],
                retryable=True,
                dependency_sha256=actual_dependency_sha256,
                causes=actual_causes,
                recovered_leases=len(recovered.recovered_job_ids),
            )

        return self._complete_success(
            job_id=job.job_id,
            attempt_id=attempt.attempt_id,
            attempt_number=attempt.attempt_number,
            worker_id=worker_id,
            dependency_sha256=desired.dependency_sha256,
            causes=causes,
            evaluation_id=evaluated.evaluation.evaluation_id,
            evaluation_created=evaluated.created,
            already_current=not evaluated.created,
            recovered_leases=len(recovered.recovered_job_ids),
        )

    def _complete_success(
        self,
        *,
        job_id: UUID,
        attempt_id: UUID,
        attempt_number: int,
        worker_id: str,
        dependency_sha256: str,
        causes: tuple[MatchInvalidationCause, ...],
        evaluation_id: UUID,
        evaluation_created: bool,
        already_current: bool,
        recovered_leases: int,
    ) -> MatchingWorkerRunResult:
        completed = self._operations.complete(
            CompleteMatchReevaluationCommand(
                job_id=job_id,
                attempt_id=attempt_id,
                worker_id=worker_id,
                finished_at=self._clock(),
                actual_dependency_sha256=dependency_sha256,
                actual_causes=causes,
                evaluation_id=evaluation_id,
                evaluation_created=evaluation_created,
                already_current=already_current,
            )
        )
        return MatchingWorkerRunResult(
            status=(
                MatchingWorkerRunStatus.ALREADY_CURRENT
                if already_current
                else MatchingWorkerRunStatus.EVALUATED
            ),
            recovered_leases=recovered_leases,
            job_id=job_id,
            user_id=completed.job.user_id,
            opportunity_id=completed.job.opportunity_id,
            attempt_number=attempt_number,
            evaluation_id=evaluation_id,
            evaluation_created=evaluation_created,
        )

    def _complete_failure(
        self,
        *,
        job_id: UUID,
        attempt_id: UUID,
        attempt_number: int,
        worker_id: str,
        error_code: str,
        retryable: bool,
        dependency_sha256: str | None,
        causes: tuple[MatchInvalidationCause, ...],
        recovered_leases: int,
    ) -> MatchingWorkerRunResult:
        completed = self._operations.complete(
            CompleteMatchReevaluationCommand(
                job_id=job_id,
                attempt_id=attempt_id,
                worker_id=worker_id,
                finished_at=self._clock(),
                actual_dependency_sha256=dependency_sha256,
                actual_causes=causes,
                retryable_failure=retryable,
                error_code=error_code,
                error_message="matching worker could not complete the evaluation",
            )
        )
        return MatchingWorkerRunResult(
            status=(
                MatchingWorkerRunStatus.RETRY_SCHEDULED
                if completed.retry_scheduled
                else MatchingWorkerRunStatus.FAILED
            ),
            recovered_leases=recovered_leases,
            job_id=job_id,
            user_id=completed.job.user_id,
            opportunity_id=completed.job.opportunity_id,
            attempt_number=attempt_number,
            error_code=error_code,
        )


def _matching_error_code(error: MatchingError) -> str:
    if isinstance(error, MatchingConcurrencyError):
        return "matching_concurrency"
    if isinstance(error, MatchingPersistenceError):
        return "matching_persistence"
    if isinstance(error, MatchingNotFoundError):
        return "matching_not_found"
    if isinstance(error, MatchingReferenceError):
        return "matching_reference"
    if isinstance(error, MatchingConflictError):
        return "matching_conflict"
    return "matching_error"

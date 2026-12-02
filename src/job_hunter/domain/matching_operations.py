"""Operational records for asynchronous deterministic matching re-evaluation."""

from __future__ import annotations

from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import AwareDatetime, ConfigDict, Field, field_validator, model_validator

from job_hunter.domain.catalog import CatalogScope
from job_hunter.domain.matching import MatchInvalidationCause
from job_hunter.domain.models import DomainModel
from job_hunter.domain.operations import OperationalJobStatus


class MatchReevaluationAttemptOutcome(StrEnum):
    RUNNING = "running"
    EVALUATED = "evaluated"
    ALREADY_CURRENT = "already_current"
    RETRY_SCHEDULED = "retry_scheduled"
    FAILED = "failed"
    LEASE_EXPIRED = "lease_expired"


class MatchReevaluationJob(DomainModel):
    job_id: UUID = Field(default_factory=uuid4)
    idempotency_key: str = Field(pattern=r"^[a-f0-9]{64}$")
    match_id: UUID
    user_id: UUID
    opportunity_id: UUID
    opportunity_scope: CatalogScope
    previous_evaluation_id: UUID | None
    expected_dependency_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    causes: tuple[MatchInvalidationCause, ...] = Field(min_length=1)
    status: OperationalJobStatus = OperationalJobStatus.PENDING
    available_at: AwareDatetime
    attempt_count: int = Field(default=0, ge=0)
    max_attempts: int = Field(ge=1, le=10)
    base_backoff_seconds: int = Field(ge=1, le=3600)
    max_backoff_seconds: int = Field(ge=1, le=86_400)
    jitter_seconds: int = Field(ge=0, le=300)
    lease_seconds: int = Field(ge=30, le=3600)
    lease_owner: str | None = Field(default=None, max_length=200)
    leased_until: AwareDatetime | None = None
    active_attempt_id: UUID | None = None
    created_at: AwareDatetime
    updated_at: AwareDatetime
    completed_at: AwareDatetime | None = None
    last_error_code: str | None = Field(default=None, max_length=100)

    @field_validator("causes")
    @classmethod
    def causes_are_unique(
        cls,
        values: tuple[MatchInvalidationCause, ...],
    ) -> tuple[MatchInvalidationCause, ...]:
        if len(values) != len(set(values)):
            raise ValueError("matching invalidation causes must be unique")
        return tuple(sorted(values, key=lambda item: item.value))

    @model_validator(mode="after")
    def valid_lifecycle(self) -> MatchReevaluationJob:
        if self.updated_at < self.created_at:
            raise ValueError("matching job update cannot precede creation")
        if self.available_at < self.created_at:
            raise ValueError("matching job availability cannot precede creation")
        if self.completed_at is not None and self.completed_at < self.created_at:
            raise ValueError("matching job completion cannot precede creation")
        if self.max_backoff_seconds < self.base_backoff_seconds:
            raise ValueError("maximum backoff cannot be lower than base backoff")
        if self.attempt_count > self.max_attempts:
            raise ValueError("attempt count cannot exceed the configured maximum")
        if (
            self.opportunity_scope.owner_user_id is not None
            and self.opportunity_scope.owner_user_id != self.user_id
        ):
            raise ValueError("matching job cannot use another user's private opportunity")
        initial = self.causes == (MatchInvalidationCause.NOT_EVALUATED,)
        if initial != (self.previous_evaluation_id is None):
            raise ValueError(
                "only a not_evaluated job, with that single cause, has no previous evaluation"
            )

        lease_values = (self.lease_owner, self.leased_until, self.active_attempt_id)
        if self.status is OperationalJobStatus.RUNNING:
            if any(value is None for value in lease_values):
                raise ValueError("running matching job requires a complete lease")
            if self.completed_at is not None:
                raise ValueError("running matching job cannot be completed")
        elif any(value is not None for value in lease_values):
            raise ValueError("only a running matching job can hold a lease")

        terminal = self.status in {
            OperationalJobStatus.SUCCEEDED,
            OperationalJobStatus.FAILED,
        }
        if terminal != (self.completed_at is not None):
            raise ValueError("terminal matching job status and completion time must agree")
        if self.status is OperationalJobStatus.FAILED and self.last_error_code is None:
            raise ValueError("failed matching job requires an error code")
        if self.status is OperationalJobStatus.SUCCEEDED and self.last_error_code is not None:
            raise ValueError("successful matching job cannot retain an error code")
        return self


class MatchReevaluationAttempt(DomainModel):
    model_config = ConfigDict(frozen=True)

    attempt_id: UUID = Field(default_factory=uuid4)
    job_id: UUID
    user_id: UUID
    opportunity_id: UUID
    attempt_number: int = Field(ge=1, le=10)
    worker_id: str = Field(min_length=1, max_length=200)
    started_at: AwareDatetime
    finished_at: AwareDatetime | None = None
    outcome: MatchReevaluationAttemptOutcome = MatchReevaluationAttemptOutcome.RUNNING
    actual_dependency_sha256: str | None = Field(
        default=None,
        pattern=r"^[a-f0-9]{64}$",
    )
    actual_causes: tuple[MatchInvalidationCause, ...] = ()
    evaluation_id: UUID | None = None
    evaluation_created: bool = False
    error_code: str | None = Field(default=None, max_length=100)
    error_message: str | None = Field(default=None, max_length=500)

    @field_validator("actual_causes")
    @classmethod
    def actual_causes_are_unique(
        cls,
        values: tuple[MatchInvalidationCause, ...],
    ) -> tuple[MatchInvalidationCause, ...]:
        if len(values) != len(set(values)):
            raise ValueError("actual matching invalidation causes must be unique")
        return tuple(sorted(values, key=lambda item: item.value))

    @model_validator(mode="after")
    def valid_result(self) -> MatchReevaluationAttempt:
        running = self.outcome is MatchReevaluationAttemptOutcome.RUNNING
        if running != (self.finished_at is None):
            raise ValueError("running matching attempt and finish time must agree")
        if self.finished_at is not None and self.finished_at < self.started_at:
            raise ValueError("matching attempt cannot finish before it starts")
        evaluated = self.outcome in {
            MatchReevaluationAttemptOutcome.EVALUATED,
            MatchReevaluationAttemptOutcome.ALREADY_CURRENT,
        }
        if evaluated != (self.evaluation_id is not None):
            raise ValueError("successful matching attempt requires an evaluation")
        if evaluated and self.actual_dependency_sha256 is None:
            raise ValueError("successful matching attempt requires a dependency hash")
        if (
            self.evaluation_created
            and self.outcome is not MatchReevaluationAttemptOutcome.EVALUATED
        ):
            raise ValueError("only an evaluated attempt can create an evaluation")
        failed = self.outcome in {
            MatchReevaluationAttemptOutcome.RETRY_SCHEDULED,
            MatchReevaluationAttemptOutcome.FAILED,
            MatchReevaluationAttemptOutcome.LEASE_EXPIRED,
        }
        if failed != (self.error_code is not None):
            raise ValueError("failed matching attempt and error code must agree")
        if not failed and self.error_message is not None:
            raise ValueError("successful or running matching attempt cannot include an error")
        return self

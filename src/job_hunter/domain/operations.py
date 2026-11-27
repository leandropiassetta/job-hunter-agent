"""Operational job and attempt models independent from a queue backend."""

from __future__ import annotations

from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import AwareDatetime, ConfigDict, Field, model_validator

from job_hunter.domain.models import DomainModel


class OperationalJobStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    RETRY_SCHEDULED = "retry_scheduled"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


SyncJobStatus = OperationalJobStatus


class SyncAttemptOutcome(StrEnum):
    RUNNING = "running"
    REMOTE_SUCCESS = "remote_success"
    REMOTE_PARTIAL = "remote_partial"
    CACHE_SUCCESS = "cache_success"
    CACHE_PARTIAL = "cache_partial"
    RETRY_SCHEDULED = "retry_scheduled"
    FAILED = "failed"
    LEASE_EXPIRED = "lease_expired"


class SourceSyncJob(DomainModel):
    job_id: UUID = Field(default_factory=uuid4)
    idempotency_key: str = Field(pattern=r"^[a-f0-9]{64}$")
    source_id: str = Field(min_length=1, max_length=100)
    source_config_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    scheduled_for: AwareDatetime
    available_at: AwareDatetime
    status: OperationalJobStatus = OperationalJobStatus.PENDING
    attempt_count: int = Field(default=0, ge=0)
    max_attempts: int = Field(ge=1, le=10)
    poll_interval_seconds: int = Field(ge=60, le=604_800)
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

    @model_validator(mode="after")
    def valid_lifecycle(self) -> SourceSyncJob:
        if self.available_at < self.scheduled_for:
            raise ValueError("job availability cannot precede its schedule")
        if self.updated_at < self.created_at:
            raise ValueError("job update cannot precede creation")
        if self.max_backoff_seconds < self.base_backoff_seconds:
            raise ValueError("maximum backoff cannot be lower than base backoff")
        if self.attempt_count > self.max_attempts:
            raise ValueError("attempt count cannot exceed the configured maximum")

        lease_values = (self.lease_owner, self.leased_until, self.active_attempt_id)
        if self.status is SyncJobStatus.RUNNING:
            if any(value is None for value in lease_values):
                raise ValueError("running job requires owner, expiration and active attempt")
            if self.completed_at is not None:
                raise ValueError("running job cannot be completed")
        elif any(value is not None for value in lease_values):
            raise ValueError("only a running job can hold a lease")

        terminal = self.status in {SyncJobStatus.SUCCEEDED, SyncJobStatus.FAILED}
        if terminal != (self.completed_at is not None):
            raise ValueError("terminal job status and completion time must agree")
        return self


class SourceSyncAttempt(DomainModel):
    model_config = ConfigDict(frozen=True)

    attempt_id: UUID = Field(default_factory=uuid4)
    job_id: UUID
    source_id: str = Field(min_length=1, max_length=100)
    attempt_number: int = Field(ge=1, le=10)
    worker_id: str = Field(min_length=1, max_length=200)
    started_at: AwareDatetime
    finished_at: AwareDatetime | None = None
    outcome: SyncAttemptOutcome = SyncAttemptOutcome.RUNNING
    remote_requested: bool = False
    remote_succeeded: bool = False
    served_from_cache: bool = False
    data_changed: bool = False
    response_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    created_count: int = Field(default=0, ge=0)
    updated_count: int = Field(default=0, ge=0)
    unchanged_count: int = Field(default=0, ge=0)
    error_count: int = Field(default=0, ge=0)
    error_code: str | None = Field(default=None, max_length=100)
    error_message: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def valid_result(self) -> SourceSyncAttempt:
        running = self.outcome is SyncAttemptOutcome.RUNNING
        if running != (self.finished_at is None):
            raise ValueError("running attempt and finish time must agree")
        if self.finished_at is not None and self.finished_at < self.started_at:
            raise ValueError("attempt cannot finish before it starts")
        if self.served_from_cache and self.remote_requested:
            raise ValueError("cache hit cannot also be a remote request")
        if self.remote_succeeded and not self.remote_requested:
            raise ValueError("remote success requires a remote request")
        return self

"""Persistence ports for source synchronization jobs and recreatable cache."""

from typing import Protocol
from uuid import UUID

from pydantic import AwareDatetime

from job_hunter.application.public_sources import (
    PublicSourceBatchCacheEntry,
    RetainedSourceBatch,
)
from job_hunter.domain.catalog import SourceSyncState
from job_hunter.domain.matching_operations import (
    MatchReevaluationAttempt,
    MatchReevaluationJob,
)
from job_hunter.domain.operations import SourceSyncAttempt, SourceSyncJob


class SourceSyncJobRepository(Protocol):
    def lock_schedule_source(self, source_id: str) -> None: ...

    def save(self, job: SourceSyncJob) -> None: ...

    def get(self, job_id: UUID) -> SourceSyncJob | None: ...

    def get_for_update(self, job_id: UUID) -> SourceSyncJob | None: ...

    def get_by_idempotency_key(self, idempotency_key: str) -> SourceSyncJob | None: ...

    def get_active_for_source(self, source_id: str) -> SourceSyncJob | None: ...

    def next_available_for_update(
        self,
        source_id: str,
        now: AwareDatetime,
    ) -> SourceSyncJob | None: ...

    def expired_leases_for_update(
        self,
        source_id: str,
        now: AwareDatetime,
        *,
        limit: int,
    ) -> list[SourceSyncJob]: ...


class SourceSyncAttemptRepository(Protocol):
    def save(self, attempt: SourceSyncAttempt) -> None: ...

    def get(self, attempt_id: UUID) -> SourceSyncAttempt | None: ...

    def list_for_job(self, job_id: UUID) -> list[SourceSyncAttempt]: ...


class OperationalSourceSyncStateRepository(Protocol):
    def save(self, state: SourceSyncState) -> None: ...

    def get(self, source_id: str) -> SourceSyncState | None: ...

    def get_for_update(self, source_id: str) -> SourceSyncState | None: ...


class PublicSourceCacheRepository(Protocol):
    def save(self, entry: PublicSourceBatchCacheEntry) -> None: ...

    def get(self, cache_key: str) -> PublicSourceBatchCacheEntry | None: ...

    def purge_expired(self, now: AwareDatetime, *, limit: int) -> int: ...


class SourceSyncRetainedBatchRepository(Protocol):
    def save(self, entry: RetainedSourceBatch) -> None: ...

    def get(self, job_id: UUID) -> RetainedSourceBatch | None: ...

    def delete(self, job_id: UUID) -> None: ...


class MatchReevaluationJobRepository(Protocol):
    def lock_identity(self, user_id: UUID, opportunity_id: UUID) -> None: ...

    def save(self, job: MatchReevaluationJob) -> None: ...

    def get(self, job_id: UUID) -> MatchReevaluationJob | None: ...

    def get_for_update(self, job_id: UUID) -> MatchReevaluationJob | None: ...

    def get_by_idempotency_key(
        self,
        idempotency_key: str,
    ) -> MatchReevaluationJob | None: ...

    def get_active(
        self,
        user_id: UUID,
        opportunity_id: UUID,
    ) -> MatchReevaluationJob | None: ...

    def next_available_for_update(
        self,
        now: AwareDatetime,
        *,
        user_id: UUID | None,
    ) -> MatchReevaluationJob | None: ...

    def expired_leases_for_update(
        self,
        now: AwareDatetime,
        *,
        user_id: UUID | None,
        limit: int,
    ) -> list[MatchReevaluationJob]: ...


class MatchReevaluationAttemptRepository(Protocol):
    def save(self, attempt: MatchReevaluationAttempt) -> None: ...

    def get(self, attempt_id: UUID) -> MatchReevaluationAttempt | None: ...

    def list_for_job(self, job_id: UUID) -> list[MatchReevaluationAttempt]: ...

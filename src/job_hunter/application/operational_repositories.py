"""Persistence ports for source synchronization jobs and recreatable cache."""

from typing import Protocol
from uuid import UUID

from pydantic import AwareDatetime

from job_hunter.application.public_sources import PublicSourceBatchCacheEntry
from job_hunter.domain.catalog import SourceSyncState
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

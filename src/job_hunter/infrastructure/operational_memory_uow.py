"""Transactional in-memory adapters for operational source job tests."""

from __future__ import annotations

from copy import deepcopy
from types import TracebackType
from uuid import UUID

from pydantic import AwareDatetime

from job_hunter.application.operational_errors import OperationalConflictError
from job_hunter.application.operational_repositories import (
    OperationalSourceSyncStateRepository,
    PublicSourceCacheRepository,
    SourceSyncAttemptRepository,
    SourceSyncJobRepository,
)
from job_hunter.application.operational_uow import OperationalUnitOfWork
from job_hunter.application.public_sources import PublicSourceBatchCacheEntry
from job_hunter.domain.catalog import SourceSyncState
from job_hunter.domain.operations import SourceSyncAttempt, SourceSyncJob, SyncJobStatus


class _OperationalMemoryStore:
    def __init__(self) -> None:
        self.jobs: dict[UUID, SourceSyncJob] = {}
        self.job_ids_by_key: dict[str, UUID] = {}
        self.attempts: dict[UUID, SourceSyncAttempt] = {}
        self.states: dict[str, SourceSyncState] = {}
        self.cache_entries: dict[str, PublicSourceBatchCacheEntry] = {}

    def clone(self) -> _OperationalMemoryStore:
        return deepcopy(self)

    def replace_from(self, source: _OperationalMemoryStore) -> None:
        self.jobs = deepcopy(source.jobs)
        self.job_ids_by_key = deepcopy(source.job_ids_by_key)
        self.attempts = deepcopy(source.attempts)
        self.states = deepcopy(source.states)
        self.cache_entries = deepcopy(source.cache_entries)


class InMemorySourceSyncJobRepository:
    def __init__(self, store: _OperationalMemoryStore) -> None:
        self._store = store

    def lock_schedule_source(self, source_id: str) -> None:
        """Concurrency locks are not modeled by this test adapter."""

    def save(self, job: SourceSyncJob) -> None:
        key_owner = self._store.job_ids_by_key.get(job.idempotency_key)
        if key_owner is not None and key_owner != job.job_id:
            raise OperationalConflictError("source sync idempotency key already exists")
        existing = self._store.jobs.get(job.job_id)
        if existing is not None:
            if existing.source_id != job.source_id:
                raise OperationalConflictError("source sync job source cannot change")
            if existing.idempotency_key != job.idempotency_key:
                raise OperationalConflictError("source sync job identity cannot change")
            if job.attempt_count < existing.attempt_count:
                raise OperationalConflictError("source sync attempt count cannot move backwards")
        self._store.jobs[job.job_id] = job.model_copy(deep=True)
        self._store.job_ids_by_key[job.idempotency_key] = job.job_id

    def get(self, job_id: UUID) -> SourceSyncJob | None:
        job = self._store.jobs.get(job_id)
        return job.model_copy(deep=True) if job is not None else None

    def get_for_update(self, job_id: UUID) -> SourceSyncJob | None:
        return self.get(job_id)

    def get_by_idempotency_key(self, idempotency_key: str) -> SourceSyncJob | None:
        job_id = self._store.job_ids_by_key.get(idempotency_key)
        return self.get(job_id) if job_id is not None else None

    def get_active_for_source(self, source_id: str) -> SourceSyncJob | None:
        active = sorted(
            (
                job
                for job in self._store.jobs.values()
                if job.source_id == source_id
                and job.status
                in {
                    SyncJobStatus.PENDING,
                    SyncJobStatus.RUNNING,
                    SyncJobStatus.RETRY_SCHEDULED,
                }
            ),
            key=lambda job: (job.created_at, str(job.job_id)),
        )
        return active[0].model_copy(deep=True) if active else None

    def next_available_for_update(
        self,
        source_id: str,
        now: AwareDatetime,
    ) -> SourceSyncJob | None:
        candidates = sorted(
            (
                job
                for job in self._store.jobs.values()
                if job.source_id == source_id
                and job.status
                in {
                    SyncJobStatus.PENDING,
                    SyncJobStatus.RETRY_SCHEDULED,
                }
                and job.available_at <= now
            ),
            key=lambda job: (job.available_at, job.created_at, str(job.job_id)),
        )
        return candidates[0].model_copy(deep=True) if candidates else None

    def expired_leases_for_update(
        self,
        source_id: str,
        now: AwareDatetime,
        *,
        limit: int,
    ) -> list[SourceSyncJob]:
        jobs = sorted(
            (
                job
                for job in self._store.jobs.values()
                if job.source_id == source_id
                and job.status is SyncJobStatus.RUNNING
                and job.leased_until is not None
                and job.leased_until <= now
            ),
            key=lambda job: (job.leased_until, str(job.job_id)),
        )[:limit]
        return [job.model_copy(deep=True) for job in jobs]


class InMemorySourceSyncAttemptRepository:
    def __init__(self, store: _OperationalMemoryStore) -> None:
        self._store = store

    def save(self, attempt: SourceSyncAttempt) -> None:
        existing = self._store.attempts.get(attempt.attempt_id)
        if existing is not None:
            if existing.finished_at is not None and existing != attempt:
                raise OperationalConflictError("completed source sync attempt is immutable")
            if existing.job_id != attempt.job_id:
                raise OperationalConflictError("source sync attempt job cannot change")
        for stored in self._store.attempts.values():
            if (
                stored.job_id == attempt.job_id
                and stored.attempt_number == attempt.attempt_number
                and stored.attempt_id != attempt.attempt_id
            ):
                raise OperationalConflictError("source sync attempt number already exists")
        self._store.attempts[attempt.attempt_id] = attempt.model_copy(deep=True)

    def get(self, attempt_id: UUID) -> SourceSyncAttempt | None:
        attempt = self._store.attempts.get(attempt_id)
        return attempt.model_copy(deep=True) if attempt is not None else None

    def list_for_job(self, job_id: UUID) -> list[SourceSyncAttempt]:
        attempts = sorted(
            (attempt for attempt in self._store.attempts.values() if attempt.job_id == job_id),
            key=lambda attempt: attempt.attempt_number,
        )
        return [attempt.model_copy(deep=True) for attempt in attempts]


class InMemoryOperationalSourceSyncStateRepository:
    def __init__(self, store: _OperationalMemoryStore) -> None:
        self._store = store

    def save(self, state: SourceSyncState) -> None:
        self._store.states[state.source_id] = state.model_copy(deep=True)

    def get(self, source_id: str) -> SourceSyncState | None:
        state = self._store.states.get(source_id)
        return state.model_copy(deep=True) if state is not None else None

    def get_for_update(self, source_id: str) -> SourceSyncState | None:
        return self.get(source_id)


class InMemoryPublicSourceCacheRepository:
    def __init__(self, store: _OperationalMemoryStore) -> None:
        self._store = store

    def save(self, entry: PublicSourceBatchCacheEntry) -> None:
        self._store.cache_entries[entry.cache_key] = entry.model_copy(deep=True)

    def get(self, cache_key: str) -> PublicSourceBatchCacheEntry | None:
        entry = self._store.cache_entries.get(cache_key)
        return entry.model_copy(deep=True) if entry is not None else None

    def purge_expired(self, now: AwareDatetime, *, limit: int) -> int:
        keys = sorted(
            key for key, entry in self._store.cache_entries.items() if entry.expires_at <= now
        )[:limit]
        for key in keys:
            del self._store.cache_entries[key]
        return len(keys)


class InMemoryOperationalUnitOfWork:
    jobs: SourceSyncJobRepository
    attempts: SourceSyncAttemptRepository
    states: OperationalSourceSyncStateRepository
    cache: PublicSourceCacheRepository

    def __init__(self, committed_store: _OperationalMemoryStore) -> None:
        self._committed_store = committed_store
        self._working_store = committed_store.clone()
        self._entered = False
        self._committed = False
        self._bind_repositories()

    def __enter__(self) -> InMemoryOperationalUnitOfWork:
        self._working_store = self._committed_store.clone()
        self._bind_repositories()
        self._entered = True
        self._committed = False
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if exc_type is not None or not self._committed:
            self.rollback()
        self._entered = False

    def commit(self) -> None:
        if not self._entered:
            raise RuntimeError("Operational Unit of Work must be entered before commit")
        self._committed_store.replace_from(self._working_store)
        self._committed = True

    def rollback(self) -> None:
        self._working_store = self._committed_store.clone()
        self._bind_repositories()
        self._committed = False

    def _bind_repositories(self) -> None:
        self.jobs = InMemorySourceSyncJobRepository(self._working_store)
        self.attempts = InMemorySourceSyncAttemptRepository(self._working_store)
        self.states = InMemoryOperationalSourceSyncStateRepository(self._working_store)
        self.cache = InMemoryPublicSourceCacheRepository(self._working_store)


class InMemoryOperationalUnitOfWorkFactory:
    def __init__(self) -> None:
        self._store = _OperationalMemoryStore()

    def __call__(self) -> OperationalUnitOfWork:
        return InMemoryOperationalUnitOfWork(self._store)

    @property
    def jobs(self) -> InMemorySourceSyncJobRepository:
        return InMemorySourceSyncJobRepository(self._store)

    @property
    def attempts(self) -> InMemorySourceSyncAttemptRepository:
        return InMemorySourceSyncAttemptRepository(self._store)

    @property
    def states(self) -> InMemoryOperationalSourceSyncStateRepository:
        return InMemoryOperationalSourceSyncStateRepository(self._store)

    @property
    def cache(self) -> InMemoryPublicSourceCacheRepository:
        return InMemoryPublicSourceCacheRepository(self._store)

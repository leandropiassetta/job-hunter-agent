"""Transactional in-memory adapters for operational source job tests."""

from __future__ import annotations

from copy import deepcopy
from types import TracebackType
from uuid import UUID

from pydantic import AwareDatetime

from job_hunter.application.operational_errors import OperationalConflictError
from job_hunter.application.operational_repositories import (
    MatchReevaluationAttemptRepository,
    MatchReevaluationJobRepository,
    OperationalSourceSyncStateRepository,
    PublicSourceCacheRepository,
    SourceSyncAttemptRepository,
    SourceSyncJobRepository,
    SourceSyncRetainedBatchRepository,
)
from job_hunter.application.operational_uow import OperationalUnitOfWork
from job_hunter.application.public_sources import (
    PublicSourceBatchCacheEntry,
    RetainedSourceBatch,
)
from job_hunter.domain.catalog import SourceSyncState
from job_hunter.domain.matching_operations import (
    MatchReevaluationAttempt,
    MatchReevaluationJob,
)
from job_hunter.domain.operations import SourceSyncAttempt, SourceSyncJob, SyncJobStatus


class _OperationalMemoryStore:
    def __init__(self) -> None:
        self.jobs: dict[UUID, SourceSyncJob] = {}
        self.job_ids_by_key: dict[str, UUID] = {}
        self.attempts: dict[UUID, SourceSyncAttempt] = {}
        self.states: dict[str, SourceSyncState] = {}
        self.cache_entries: dict[str, PublicSourceBatchCacheEntry] = {}
        self.retained_batches: dict[UUID, RetainedSourceBatch] = {}
        self.match_jobs: dict[UUID, MatchReevaluationJob] = {}
        self.match_job_ids_by_key: dict[str, UUID] = {}
        self.match_attempts: dict[UUID, MatchReevaluationAttempt] = {}

    def clone(self) -> _OperationalMemoryStore:
        return deepcopy(self)

    def replace_from(self, source: _OperationalMemoryStore) -> None:
        self.jobs = deepcopy(source.jobs)
        self.job_ids_by_key = deepcopy(source.job_ids_by_key)
        self.attempts = deepcopy(source.attempts)
        self.states = deepcopy(source.states)
        self.cache_entries = deepcopy(source.cache_entries)
        self.retained_batches = deepcopy(source.retained_batches)
        self.match_jobs = deepcopy(source.match_jobs)
        self.match_job_ids_by_key = deepcopy(source.match_job_ids_by_key)
        self.match_attempts = deepcopy(source.match_attempts)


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


class InMemorySourceSyncRetainedBatchRepository:
    def __init__(self, store: _OperationalMemoryStore) -> None:
        self._store = store

    def save(self, entry: RetainedSourceBatch) -> None:
        if entry.job_id not in self._store.jobs:
            raise OperationalConflictError("retained batch requires an existing job")
        self._store.retained_batches[entry.job_id] = entry.model_copy(deep=True)

    def get(self, job_id: UUID) -> RetainedSourceBatch | None:
        entry = self._store.retained_batches.get(job_id)
        return entry.model_copy(deep=True) if entry is not None else None

    def delete(self, job_id: UUID) -> None:
        self._store.retained_batches.pop(job_id, None)


class InMemoryMatchReevaluationJobRepository:
    def __init__(self, store: _OperationalMemoryStore) -> None:
        self._store = store

    def lock_identity(self, user_id: UUID, opportunity_id: UUID) -> None:
        """Concurrency locks are not modeled by this test adapter."""

    def save(self, job: MatchReevaluationJob) -> None:
        key_owner = self._store.match_job_ids_by_key.get(job.idempotency_key)
        if key_owner is not None and key_owner != job.job_id:
            raise OperationalConflictError("matching job idempotency key already exists")
        existing = self._store.match_jobs.get(job.job_id)
        if existing is not None:
            if (
                existing.match_id != job.match_id
                or existing.user_id != job.user_id
                or existing.opportunity_id != job.opportunity_id
                or existing.idempotency_key != job.idempotency_key
                or existing.opportunity_scope != job.opportunity_scope
                or existing.previous_evaluation_id != job.previous_evaluation_id
                or existing.expected_dependency_sha256 != job.expected_dependency_sha256
                or existing.causes != job.causes
                or existing.created_at != job.created_at
            ):
                raise OperationalConflictError("matching job identity cannot change")
            if job.attempt_count < existing.attempt_count:
                raise OperationalConflictError("matching attempt count cannot move backwards")
        self._store.match_jobs[job.job_id] = job.model_copy(deep=True)
        self._store.match_job_ids_by_key[job.idempotency_key] = job.job_id

    def get(self, job_id: UUID) -> MatchReevaluationJob | None:
        job = self._store.match_jobs.get(job_id)
        return job.model_copy(deep=True) if job is not None else None

    def get_for_update(self, job_id: UUID) -> MatchReevaluationJob | None:
        return self.get(job_id)

    def list_all(self) -> list[MatchReevaluationJob]:
        """Inspection helper for tests and local development."""

        return [
            job.model_copy(deep=True)
            for job in sorted(self._store.match_jobs.values(), key=lambda item: item.created_at)
        ]

    def get_by_idempotency_key(
        self,
        idempotency_key: str,
    ) -> MatchReevaluationJob | None:
        job_id = self._store.match_job_ids_by_key.get(idempotency_key)
        return self.get(job_id) if job_id is not None else None

    def get_active(
        self,
        user_id: UUID,
        opportunity_id: UUID,
    ) -> MatchReevaluationJob | None:
        jobs = sorted(
            (
                job
                for job in self._store.match_jobs.values()
                if job.user_id == user_id
                and job.opportunity_id == opportunity_id
                and job.status
                in {
                    SyncJobStatus.PENDING,
                    SyncJobStatus.RUNNING,
                    SyncJobStatus.RETRY_SCHEDULED,
                }
            ),
            key=lambda job: (job.created_at, str(job.job_id)),
        )
        return jobs[0].model_copy(deep=True) if jobs else None

    def next_available_for_update(
        self,
        now: AwareDatetime,
        *,
        user_id: UUID | None,
    ) -> MatchReevaluationJob | None:
        jobs = sorted(
            (
                job
                for job in self._store.match_jobs.values()
                if (user_id is None or job.user_id == user_id)
                and job.status
                in {
                    SyncJobStatus.PENDING,
                    SyncJobStatus.RETRY_SCHEDULED,
                }
                and job.available_at <= now
            ),
            key=lambda job: (job.available_at, job.created_at, str(job.job_id)),
        )
        return jobs[0].model_copy(deep=True) if jobs else None

    def expired_leases_for_update(
        self,
        now: AwareDatetime,
        *,
        user_id: UUID | None,
        limit: int,
    ) -> list[MatchReevaluationJob]:
        jobs = sorted(
            (
                job
                for job in self._store.match_jobs.values()
                if (user_id is None or job.user_id == user_id)
                and job.status is SyncJobStatus.RUNNING
                and job.leased_until is not None
                and job.leased_until <= now
            ),
            key=lambda job: (job.leased_until, str(job.job_id)),
        )[:limit]
        return [job.model_copy(deep=True) for job in jobs]


class InMemoryMatchReevaluationAttemptRepository:
    def __init__(self, store: _OperationalMemoryStore) -> None:
        self._store = store

    def save(self, attempt: MatchReevaluationAttempt) -> None:
        existing = self._store.match_attempts.get(attempt.attempt_id)
        if existing is not None:
            if existing.finished_at is not None and existing != attempt:
                raise OperationalConflictError("completed matching attempt is immutable")
            if (
                existing.job_id != attempt.job_id
                or existing.user_id != attempt.user_id
                or existing.opportunity_id != attempt.opportunity_id
                or existing.attempt_number != attempt.attempt_number
                or existing.worker_id != attempt.worker_id
                or existing.started_at != attempt.started_at
            ):
                raise OperationalConflictError("matching attempt identity cannot change")
        for stored in self._store.match_attempts.values():
            if (
                stored.job_id == attempt.job_id
                and stored.attempt_number == attempt.attempt_number
                and stored.attempt_id != attempt.attempt_id
            ):
                raise OperationalConflictError("matching attempt number already exists")
        self._store.match_attempts[attempt.attempt_id] = attempt.model_copy(deep=True)

    def get(self, attempt_id: UUID) -> MatchReevaluationAttempt | None:
        attempt = self._store.match_attempts.get(attempt_id)
        return attempt.model_copy(deep=True) if attempt is not None else None

    def list_for_job(self, job_id: UUID) -> list[MatchReevaluationAttempt]:
        attempts = sorted(
            (
                attempt
                for attempt in self._store.match_attempts.values()
                if attempt.job_id == job_id
            ),
            key=lambda attempt: attempt.attempt_number,
        )
        return [attempt.model_copy(deep=True) for attempt in attempts]


class InMemoryOperationalUnitOfWork:
    jobs: SourceSyncJobRepository
    attempts: SourceSyncAttemptRepository
    states: OperationalSourceSyncStateRepository
    cache: PublicSourceCacheRepository
    retained_batches: SourceSyncRetainedBatchRepository
    match_jobs: MatchReevaluationJobRepository
    match_attempts: MatchReevaluationAttemptRepository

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
        self.retained_batches = InMemorySourceSyncRetainedBatchRepository(self._working_store)
        self.match_jobs = InMemoryMatchReevaluationJobRepository(self._working_store)
        self.match_attempts = InMemoryMatchReevaluationAttemptRepository(self._working_store)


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
    def retained_batches(self) -> InMemorySourceSyncRetainedBatchRepository:
        return InMemorySourceSyncRetainedBatchRepository(self._store)

    @property
    def matching_jobs(self) -> InMemoryMatchReevaluationJobRepository:
        return InMemoryMatchReevaluationJobRepository(self._store)

    @property
    def matching_attempts(self) -> InMemoryMatchReevaluationAttemptRepository:
        return InMemoryMatchReevaluationAttemptRepository(self._store)

    @property
    def states(self) -> InMemoryOperationalSourceSyncStateRepository:
        return InMemoryOperationalSourceSyncStateRepository(self._store)

    @property
    def cache(self) -> InMemoryPublicSourceCacheRepository:
        return InMemoryPublicSourceCacheRepository(self._store)

    @property
    def match_jobs(self) -> InMemoryMatchReevaluationJobRepository:
        return InMemoryMatchReevaluationJobRepository(self._store)

    @property
    def match_attempts(self) -> InMemoryMatchReevaluationAttemptRepository:
        return InMemoryMatchReevaluationAttemptRepository(self._store)

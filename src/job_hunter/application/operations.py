"""Deterministic scheduler, lease and retry use cases for source jobs."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from uuid import UUID

from pydantic import AwareDatetime, ConfigDict, Field

from job_hunter.application.operational_errors import (
    OperationalConflictError,
    OperationalLeaseLostError,
)
from job_hunter.application.operational_uow import OperationalUnitOfWorkFactory
from job_hunter.application.public_sources import (
    PublicCollectionBatch,
    PublicSourceBatchCacheEntry,
    RetainedSourceBatch,
)
from job_hunter.domain.catalog import SourceSyncState
from job_hunter.domain.models import DomainModel
from job_hunter.domain.operations import (
    SourceSyncAttempt,
    SourceSyncJob,
    SyncAttemptOutcome,
    SyncJobStatus,
)


class ImmutableOperationalModel(DomainModel):
    model_config = ConfigDict(frozen=True)


class ScheduleSourceSyncCommand(ImmutableOperationalModel):
    source_id: str = Field(min_length=1, max_length=100)
    source_config_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    scheduled_at: AwareDatetime
    poll_interval_seconds: int = Field(ge=60, le=604_800)
    max_attempts: int = Field(ge=1, le=10)
    base_backoff_seconds: int = Field(ge=1, le=3600)
    max_backoff_seconds: int = Field(ge=1, le=86_400)
    jitter_seconds: int = Field(ge=0, le=300)
    lease_seconds: int = Field(ge=30, le=3600)


class ScheduleSourceSyncResult(ImmutableOperationalModel):
    job: SourceSyncJob | None
    created: bool
    due: bool


class ClaimSourceSyncCommand(ImmutableOperationalModel):
    source_id: str = Field(min_length=1, max_length=100)
    worker_id: str = Field(min_length=1, max_length=200)
    claimed_at: AwareDatetime


class ClaimedSourceSync(ImmutableOperationalModel):
    job: SourceSyncJob
    attempt: SourceSyncAttempt


class CompleteSourceSyncCommand(ImmutableOperationalModel):
    job_id: UUID
    attempt_id: UUID
    worker_id: str = Field(min_length=1, max_length=200)
    finished_at: AwareDatetime
    remote_requested: bool
    remote_succeeded: bool
    served_from_cache: bool
    data_changed: bool
    response_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    created_count: int = Field(default=0, ge=0)
    updated_count: int = Field(default=0, ge=0)
    unchanged_count: int = Field(default=0, ge=0)
    error_count: int = Field(default=0, ge=0)
    retryable_failure: bool = False
    error_code: str | None = Field(default=None, max_length=100)
    error_message: str | None = Field(default=None, max_length=500)


class RetainSourceBatchCommand(ImmutableOperationalModel):
    """Keep the listing used by a running attempt (ADR-0027, decision 4)."""

    job_id: UUID
    attempt_id: UUID
    worker_id: str = Field(min_length=1, max_length=200)
    retained_at: AwareDatetime
    batch: PublicCollectionBatch


class CompleteSourceSyncResult(ImmutableOperationalModel):
    job: SourceSyncJob
    attempt: SourceSyncAttempt
    state: SourceSyncState
    retry_scheduled: bool


class RecoverLeasesResult(ImmutableOperationalModel):
    recovered_job_ids: tuple[UUID, ...]


class SourceOperationsService:
    """Coordinate short operational transactions without holding locks over I/O."""

    def __init__(self, unit_of_work_factory: OperationalUnitOfWorkFactory) -> None:
        self._unit_of_work_factory = unit_of_work_factory

    def schedule(self, command: ScheduleSourceSyncCommand) -> ScheduleSourceSyncResult:
        slot = _schedule_slot(command.scheduled_at, command.poll_interval_seconds)
        idempotency_key = _job_idempotency_key(command.source_id, slot)
        with self._unit_of_work_factory() as unit_of_work:
            unit_of_work.jobs.lock_schedule_source(command.source_id)
            state = unit_of_work.states.get(command.source_id)
            if (
                state is not None
                and state.next_allowed_at is not None
                and command.scheduled_at < state.next_allowed_at
            ):
                return ScheduleSourceSyncResult(job=None, created=False, due=False)

            existing = unit_of_work.jobs.get_by_idempotency_key(idempotency_key)
            if existing is not None:
                return ScheduleSourceSyncResult(job=existing, created=False, due=True)

            active = unit_of_work.jobs.get_active_for_source(command.source_id)
            if active is not None:
                return ScheduleSourceSyncResult(job=active, created=False, due=True)

            job = SourceSyncJob(
                idempotency_key=idempotency_key,
                source_id=command.source_id,
                source_config_sha256=command.source_config_sha256,
                scheduled_for=slot,
                available_at=command.scheduled_at,
                max_attempts=command.max_attempts,
                poll_interval_seconds=command.poll_interval_seconds,
                base_backoff_seconds=command.base_backoff_seconds,
                max_backoff_seconds=command.max_backoff_seconds,
                jitter_seconds=command.jitter_seconds,
                lease_seconds=command.lease_seconds,
                created_at=command.scheduled_at,
                updated_at=command.scheduled_at,
            )
            unit_of_work.jobs.save(job)
            unit_of_work.commit()
            return ScheduleSourceSyncResult(job=job, created=True, due=True)

    def claim(self, command: ClaimSourceSyncCommand) -> ClaimedSourceSync | None:
        with self._unit_of_work_factory() as unit_of_work:
            job = unit_of_work.jobs.next_available_for_update(
                command.source_id,
                command.claimed_at,
            )
            if job is None:
                return None

            attempt_number = job.attempt_count + 1
            if attempt_number > job.max_attempts:
                raise OperationalConflictError("available job exhausted its attempts")
            attempt = SourceSyncAttempt(
                job_id=job.job_id,
                source_id=job.source_id,
                attempt_number=attempt_number,
                worker_id=command.worker_id,
                started_at=command.claimed_at,
            )
            claimed_job = job.model_copy(
                update={
                    "status": SyncJobStatus.RUNNING,
                    "attempt_count": attempt_number,
                    "lease_owner": command.worker_id,
                    "leased_until": command.claimed_at + timedelta(seconds=job.lease_seconds),
                    "active_attempt_id": attempt.attempt_id,
                    "updated_at": command.claimed_at,
                    "last_error_code": None,
                }
            )
            unit_of_work.attempts.save(attempt)
            unit_of_work.jobs.save(claimed_job)
            unit_of_work.commit()
            return ClaimedSourceSync(job=claimed_job, attempt=attempt)

    def complete(
        self,
        command: CompleteSourceSyncCommand,
    ) -> CompleteSourceSyncResult:
        with self._unit_of_work_factory() as unit_of_work:
            job = unit_of_work.jobs.get_for_update(command.job_id)
            if job is None:
                raise OperationalConflictError("source sync job was not found")
            attempt = unit_of_work.attempts.get(command.attempt_id)
            self._require_live_lease(
                job,
                attempt,
                worker_id=command.worker_id,
                attempt_id=command.attempt_id,
                at=command.finished_at,
            )
            assert attempt is not None

            can_retry = command.retryable_failure and job.attempt_count < job.max_attempts
            successful = not command.retryable_failure and (
                command.remote_succeeded or command.served_from_cache
            )
            if can_retry:
                retry_at = command.finished_at + timedelta(
                    seconds=operational_retry_delay_seconds(
                        job_id=job.job_id,
                        attempt_count=job.attempt_count,
                        base_backoff_seconds=job.base_backoff_seconds,
                        max_backoff_seconds=job.max_backoff_seconds,
                        jitter_seconds=job.jitter_seconds,
                    )
                )
                status = SyncJobStatus.RETRY_SCHEDULED
                completed_at = None
                available_at = retry_at
                outcome = SyncAttemptOutcome.RETRY_SCHEDULED
            elif successful:
                status = SyncJobStatus.SUCCEEDED
                completed_at = command.finished_at
                available_at = job.available_at
                outcome = _success_outcome(command)
            else:
                status = SyncJobStatus.FAILED
                completed_at = command.finished_at
                available_at = job.available_at
                outcome = SyncAttemptOutcome.FAILED

            completed_attempt = attempt.model_copy(
                update={
                    "finished_at": command.finished_at,
                    "outcome": outcome,
                    "remote_requested": command.remote_requested,
                    "remote_succeeded": command.remote_succeeded,
                    "served_from_cache": command.served_from_cache,
                    "data_changed": command.data_changed,
                    "response_sha256": command.response_sha256,
                    "created_count": command.created_count,
                    "updated_count": command.updated_count,
                    "unchanged_count": command.unchanged_count,
                    "error_count": command.error_count,
                    "error_code": command.error_code,
                    "error_message": command.error_message,
                }
            )
            updated_job = job.model_copy(
                update={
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
            state = self._updated_state(
                unit_of_work.states.get_for_update(job.source_id),
                updated_job,
                command,
                successful=successful,
                next_allowed_at=(
                    available_at
                    if can_retry
                    else command.finished_at + timedelta(seconds=job.poll_interval_seconds)
                ),
            )
            unit_of_work.attempts.save(completed_attempt)
            unit_of_work.jobs.save(updated_job)
            unit_of_work.states.save(state)
            if not can_retry:
                unit_of_work.retained_batches.delete(job.job_id)
            unit_of_work.commit()
            return CompleteSourceSyncResult(
                job=updated_job,
                attempt=completed_attempt,
                state=state,
                retry_scheduled=can_retry,
            )

    def recover_expired_leases(
        self,
        source_id: str,
        now: AwareDatetime,
        *,
        limit: int = 100,
    ) -> RecoverLeasesResult:
        recovered: list[UUID] = []
        with self._unit_of_work_factory() as unit_of_work:
            jobs = unit_of_work.jobs.expired_leases_for_update(
                source_id,
                now,
                limit=limit,
            )
            for job in jobs:
                if job.active_attempt_id is None:
                    raise OperationalConflictError("expired job has no active attempt")
                attempt = unit_of_work.attempts.get(job.active_attempt_id)
                if attempt is None or attempt.outcome is not SyncAttemptOutcome.RUNNING:
                    raise OperationalConflictError("expired job attempt is missing or completed")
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
                completed_attempt = attempt.model_copy(
                    update={
                        "finished_at": now,
                        "outcome": SyncAttemptOutcome.LEASE_EXPIRED,
                        "error_count": 1,
                        "error_code": "lease_expired",
                        "error_message": "worker lease expired before completion",
                    }
                )
                updated_job = job.model_copy(
                    update={
                        "status": (
                            SyncJobStatus.RETRY_SCHEDULED if can_retry else SyncJobStatus.FAILED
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
                previous_state = unit_of_work.states.get_for_update(job.source_id)
                state = SourceSyncState(
                    source_id=job.source_id,
                    last_attempt_at=now,
                    last_remote_success_at=(
                        previous_state.last_remote_success_at
                        if previous_state is not None
                        else None
                    ),
                    last_cache_hit_at=(
                        previous_state.last_cache_hit_at if previous_state is not None else None
                    ),
                    last_data_change_at=(
                        previous_state.last_data_change_at if previous_state is not None else None
                    ),
                    next_allowed_at=(
                        available_at
                        if can_retry
                        else now + timedelta(seconds=job.poll_interval_seconds)
                    ),
                    cursor=previous_state.cursor if previous_state is not None else None,
                    etag=previous_state.etag if previous_state is not None else None,
                    last_modified=(
                        previous_state.last_modified if previous_state is not None else None
                    ),
                    consecutive_failures=(
                        (previous_state.consecutive_failures if previous_state else 0) + 1
                    ),
                    last_error_code="lease_expired",
                    last_job_id=job.job_id,
                )
                unit_of_work.attempts.save(completed_attempt)
                unit_of_work.jobs.save(updated_job)
                unit_of_work.states.save(state)
                if not can_retry:
                    unit_of_work.retained_batches.delete(job.job_id)
                recovered.append(job.job_id)
            if recovered:
                unit_of_work.commit()
        return RecoverLeasesResult(recovered_job_ids=tuple(recovered))

    def retain_batch(self, command: RetainSourceBatchCommand) -> None:
        """Keep the listing of a running attempt as operational state of its job.

        Written under the same job lock and lease checks as completion, so a
        worker that lost its lease can never write after recovery or completion
        made the job terminal and discarded the listing. A listing served from
        the cache keeps its original remote time and hash. Discarded in the
        transaction that makes the job terminal, independently of the cache TTL.
        """

        batch = command.batch.model_copy(
            update={"served_from_cache": False, "cache_stored_at": None}
        )
        entry = RetainedSourceBatch(
            job_id=command.job_id,
            source_id=batch.source_id,
            stored_at=command.retained_at,
            batch=batch,
        )
        with self._unit_of_work_factory() as unit_of_work:
            job = unit_of_work.jobs.get_for_update(command.job_id)
            if job is None:
                raise OperationalConflictError("source sync job was not found")
            if job.source_id != batch.source_id:
                raise OperationalConflictError("retained batch source must match its job")
            self._require_live_lease(
                job,
                unit_of_work.attempts.get(command.attempt_id),
                worker_id=command.worker_id,
                attempt_id=command.attempt_id,
                at=command.retained_at,
            )
            unit_of_work.retained_batches.save(entry)
            unit_of_work.commit()

    def get_retained_batch(self, job_id: UUID) -> PublicCollectionBatch | None:
        """Replay of the job's own remote listing; never a new remote query."""

        with self._unit_of_work_factory() as unit_of_work:
            entry = unit_of_work.retained_batches.get(job_id)
        if entry is None:
            return None
        return entry.batch.model_copy(
            update={"served_from_cache": True, "cache_stored_at": entry.stored_at}
        )

    def get_cached_batch(
        self,
        cache_key: str,
        now: AwareDatetime,
    ) -> PublicCollectionBatch | None:
        with self._unit_of_work_factory() as unit_of_work:
            entry = unit_of_work.cache.get(cache_key)
            if entry is None or entry.expires_at <= now:
                return None
            return entry.batch.model_copy(
                update={
                    "served_from_cache": True,
                    "cache_stored_at": entry.stored_at,
                }
            )

    def put_cached_batch(
        self,
        *,
        cache_key: str,
        batch: PublicCollectionBatch,
        stored_at: AwareDatetime,
        ttl_seconds: int,
    ) -> None:
        if ttl_seconds <= 0:
            return
        entry = PublicSourceBatchCacheEntry(
            cache_key=cache_key,
            source_id=batch.source_id,
            stored_at=stored_at,
            expires_at=stored_at + timedelta(seconds=ttl_seconds),
            batch=batch,
        )
        with self._unit_of_work_factory() as unit_of_work:
            unit_of_work.cache.save(entry)
            unit_of_work.commit()

    def purge_expired_cache(self, now: AwareDatetime, *, limit: int = 1000) -> int:
        with self._unit_of_work_factory() as unit_of_work:
            purged = unit_of_work.cache.purge_expired(now, limit=limit)
            if purged:
                unit_of_work.commit()
            return purged

    @staticmethod
    def _require_live_lease(
        job: SourceSyncJob,
        attempt: SourceSyncAttempt | None,
        *,
        worker_id: str,
        attempt_id: UUID,
        at: AwareDatetime,
    ) -> None:
        if (
            job.status is not SyncJobStatus.RUNNING
            or job.lease_owner != worker_id
            or job.active_attempt_id != attempt_id
            or attempt is None
        ):
            raise OperationalLeaseLostError("worker no longer owns this source sync job")
        if job.leased_until is None or at > job.leased_until:
            raise OperationalLeaseLostError("source sync job lease expired before completion")
        if attempt.outcome is not SyncAttemptOutcome.RUNNING:
            raise OperationalConflictError("source sync attempt was already completed")

    @staticmethod
    def _updated_state(
        previous: SourceSyncState | None,
        job: SourceSyncJob,
        command: CompleteSourceSyncCommand,
        *,
        successful: bool,
        next_allowed_at: AwareDatetime,
    ) -> SourceSyncState:
        return SourceSyncState(
            source_id=job.source_id,
            last_attempt_at=command.finished_at,
            last_remote_success_at=(
                command.finished_at
                if command.remote_succeeded
                else previous.last_remote_success_at
                if previous is not None
                else None
            ),
            last_cache_hit_at=(
                command.finished_at
                if command.served_from_cache
                else previous.last_cache_hit_at
                if previous is not None
                else None
            ),
            last_data_change_at=_last_data_change_at(previous, command),
            next_allowed_at=next_allowed_at,
            cursor=previous.cursor if previous is not None else None,
            etag=previous.etag if previous is not None else None,
            last_modified=previous.last_modified if previous is not None else None,
            consecutive_failures=(
                0
                if successful
                else (previous.consecutive_failures if previous is not None else 0) + 1
            ),
            last_error_code=command.error_code,
            last_job_id=job.job_id,
        )


def _last_data_change_at(
    previous: SourceSyncState | None,
    command: CompleteSourceSyncCommand,
) -> AwareDatetime | None:
    """Attribute every data change to the remote success that obtained the data.

    A cached batch is the response of the latest remote success (the worker
    stores it right after collecting), so a change applied while replaying it,
    for example on a retry, is dated by that remote success and never recorded
    as a new remote query (ADR-0027, decision 4).
    """

    previous_change = previous.last_data_change_at if previous is not None else None
    if not command.data_changed:
        return previous_change
    if command.remote_succeeded:
        return command.finished_at
    if previous is not None and previous.last_remote_success_at is not None:
        return max(
            (value for value in (previous_change, previous.last_remote_success_at) if value),
        )
    return previous_change


def public_source_cache_key(
    source_id: str,
    source_config_hash: str,
    adapter_version: str,
    schema_version: str,
) -> str:
    value = "\x1f".join((source_id, source_config_hash, adapter_version, schema_version)).encode()
    return hashlib.sha256(value).hexdigest()


def _schedule_slot(value: datetime, interval_seconds: int) -> datetime:
    epoch_seconds = int(value.timestamp())
    slot_seconds = epoch_seconds - (epoch_seconds % interval_seconds)
    return datetime.fromtimestamp(slot_seconds, tz=UTC)


def _job_idempotency_key(source_id: str, slot: datetime) -> str:
    return hashlib.sha256(f"source_sync\x1f{source_id}\x1f{slot.isoformat()}".encode()).hexdigest()


def operational_retry_delay_seconds(
    *,
    job_id: UUID,
    attempt_count: int,
    base_backoff_seconds: int,
    max_backoff_seconds: int,
    jitter_seconds: int,
) -> int:
    exponent: int = max(attempt_count - 1, 0)
    backoff: int = min(
        max_backoff_seconds,
        base_backoff_seconds * (2**exponent),
    )
    if jitter_seconds == 0:
        return backoff
    digest = hashlib.sha256(f"{job_id}:{attempt_count}".encode()).digest()
    jitter = int.from_bytes(digest[:4], "big") % (jitter_seconds + 1)
    return backoff + jitter


def _success_outcome(command: CompleteSourceSyncCommand) -> SyncAttemptOutcome:
    partial = command.error_count > 0
    if command.served_from_cache:
        return SyncAttemptOutcome.CACHE_PARTIAL if partial else SyncAttemptOutcome.CACHE_SUCCESS
    return SyncAttemptOutcome.REMOTE_PARTIAL if partial else SyncAttemptOutcome.REMOTE_SUCCESS

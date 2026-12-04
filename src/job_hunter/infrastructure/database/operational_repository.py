"""PostgreSQL repositories for scheduler, worker, attempts and cache."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from uuid import UUID

from pydantic import AwareDatetime, ValidationError
from sqlalchemy import delete, select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from job_hunter.application.operational_errors import (
    OperationalConflictError,
    OperationalPersistenceError,
)
from job_hunter.application.public_sources import (
    PublicCollectionBatch,
    PublicSourceBatchCacheEntry,
    RetainedSourceBatch,
)
from job_hunter.domain.catalog import SourceSyncState
from job_hunter.domain.operations import (
    SourceSyncAttempt,
    SourceSyncJob,
    SyncAttemptOutcome,
    SyncJobStatus,
)
from job_hunter.infrastructure.database.operational_models import (
    PublicSourceBatchCacheRecord,
    SourceSyncAttemptRecord,
    SourceSyncJobRecord,
    SourceSyncRetainedBatchRecord,
    SourceSyncStateRecord,
)


def _store_call[ResultT](operation: Callable[[], ResultT]) -> ResultT:
    try:
        return operation()
    except IntegrityError as error:
        raise OperationalConflictError(
            "operational data violates a persistence invariant"
        ) from error
    except SQLAlchemyError as error:
        raise OperationalPersistenceError("operational store failed") from error


def _job_from_record(record: SourceSyncJobRecord) -> SourceSyncJob:
    try:
        return SourceSyncJob(
            job_id=record.job_id,
            idempotency_key=record.idempotency_key,
            source_id=record.source_id,
            source_config_sha256=record.source_config_sha256,
            scheduled_for=record.scheduled_for,
            available_at=record.available_at,
            status=SyncJobStatus(record.status),
            attempt_count=record.attempt_count,
            max_attempts=record.max_attempts,
            poll_interval_seconds=record.poll_interval_seconds,
            base_backoff_seconds=record.base_backoff_seconds,
            max_backoff_seconds=record.max_backoff_seconds,
            jitter_seconds=record.jitter_seconds,
            lease_seconds=record.lease_seconds,
            lease_owner=record.lease_owner,
            leased_until=record.leased_until,
            active_attempt_id=record.active_attempt_id,
            created_at=record.created_at,
            updated_at=record.updated_at,
            completed_at=record.completed_at,
            last_error_code=record.last_error_code,
        )
    except (ValidationError, ValueError) as error:
        raise OperationalPersistenceError("stored source sync job is invalid") from error


def _attempt_from_record(record: SourceSyncAttemptRecord) -> SourceSyncAttempt:
    try:
        return SourceSyncAttempt(
            attempt_id=record.attempt_id,
            job_id=record.job_id,
            source_id=record.source_id,
            attempt_number=record.attempt_number,
            worker_id=record.worker_id,
            started_at=record.started_at,
            finished_at=record.finished_at,
            outcome=SyncAttemptOutcome(record.outcome),
            remote_requested=record.remote_requested,
            remote_succeeded=record.remote_succeeded,
            served_from_cache=record.served_from_cache,
            data_changed=record.data_changed,
            response_sha256=record.response_sha256,
            created_count=record.created_count,
            updated_count=record.updated_count,
            unchanged_count=record.unchanged_count,
            error_count=record.error_count,
            error_code=record.error_code,
            error_message=record.error_message,
        )
    except (ValidationError, ValueError) as error:
        raise OperationalPersistenceError("stored source sync attempt is invalid") from error


def _state_from_record(record: SourceSyncStateRecord) -> SourceSyncState:
    try:
        return SourceSyncState(
            source_id=record.source_id,
            last_attempt_at=record.last_attempt_at,
            last_remote_success_at=record.last_remote_success_at,
            last_cache_hit_at=record.last_cache_hit_at,
            last_data_change_at=record.last_data_change_at,
            next_allowed_at=record.next_allowed_at,
            cursor=record.cursor,
            etag=record.etag,
            last_modified=record.last_modified,
            consecutive_failures=record.consecutive_failures,
            last_error_code=record.last_error_code,
            last_job_id=record.last_job_id,
        )
    except (ValidationError, ValueError) as error:
        raise OperationalPersistenceError("stored source sync state is invalid") from error


class SqlAlchemySourceSyncJobRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def lock_schedule_source(self, source_id: str) -> None:
        statement = text("SELECT pg_advisory_xact_lock(hashtextextended(:source_id, 0))")
        _store_call(
            lambda: self._session.execute(
                statement,
                {"source_id": source_id},
            )
        )

    def save(self, job: SourceSyncJob) -> None:
        record = _store_call(lambda: self._session.get(SourceSyncJobRecord, job.job_id))
        if record is None:
            record = SourceSyncJobRecord(
                job_id=job.job_id,
                idempotency_key=job.idempotency_key,
                source_id=job.source_id,
                source_config_sha256=job.source_config_sha256,
                scheduled_for=job.scheduled_for,
                available_at=job.available_at,
                status=job.status.value,
                attempt_count=job.attempt_count,
                max_attempts=job.max_attempts,
                poll_interval_seconds=job.poll_interval_seconds,
                base_backoff_seconds=job.base_backoff_seconds,
                max_backoff_seconds=job.max_backoff_seconds,
                jitter_seconds=job.jitter_seconds,
                lease_seconds=job.lease_seconds,
                lease_owner=job.lease_owner,
                leased_until=job.leased_until,
                active_attempt_id=job.active_attempt_id,
                created_at=job.created_at,
                updated_at=job.updated_at,
                completed_at=job.completed_at,
                last_error_code=job.last_error_code,
            )
            self._session.add(record)
        else:
            current = _job_from_record(record)
            if (
                current.idempotency_key != job.idempotency_key
                or current.source_id != job.source_id
                or current.created_at != job.created_at
            ):
                raise OperationalConflictError("source sync job identity cannot change")
            record.source_config_sha256 = job.source_config_sha256
            record.scheduled_for = job.scheduled_for
            record.available_at = job.available_at
            record.status = job.status.value
            record.attempt_count = job.attempt_count
            record.max_attempts = job.max_attempts
            record.poll_interval_seconds = job.poll_interval_seconds
            record.base_backoff_seconds = job.base_backoff_seconds
            record.max_backoff_seconds = job.max_backoff_seconds
            record.jitter_seconds = job.jitter_seconds
            record.lease_seconds = job.lease_seconds
            record.lease_owner = job.lease_owner
            record.leased_until = job.leased_until
            record.active_attempt_id = job.active_attempt_id
            record.updated_at = job.updated_at
            record.completed_at = job.completed_at
            record.last_error_code = job.last_error_code
        self._flush()

    def get(self, job_id: UUID) -> SourceSyncJob | None:
        record = _store_call(lambda: self._session.get(SourceSyncJobRecord, job_id))
        return _job_from_record(record) if record is not None else None

    def get_for_update(self, job_id: UUID) -> SourceSyncJob | None:
        statement = (
            select(SourceSyncJobRecord)
            .where(SourceSyncJobRecord.job_id == job_id)
            .with_for_update()
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _job_from_record(record) if record is not None else None

    def get_by_idempotency_key(self, idempotency_key: str) -> SourceSyncJob | None:
        statement = select(SourceSyncJobRecord).where(
            SourceSyncJobRecord.idempotency_key == idempotency_key
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _job_from_record(record) if record is not None else None

    def get_active_for_source(self, source_id: str) -> SourceSyncJob | None:
        statement = (
            select(SourceSyncJobRecord)
            .where(
                SourceSyncJobRecord.source_id == source_id,
                SourceSyncJobRecord.status.in_(
                    (
                        SyncJobStatus.PENDING.value,
                        SyncJobStatus.RUNNING.value,
                        SyncJobStatus.RETRY_SCHEDULED.value,
                    )
                ),
            )
            .order_by(SourceSyncJobRecord.created_at, SourceSyncJobRecord.job_id)
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _job_from_record(record) if record is not None else None

    def next_available_for_update(
        self,
        source_id: str,
        now: AwareDatetime,
    ) -> SourceSyncJob | None:
        statement = (
            select(SourceSyncJobRecord)
            .where(
                SourceSyncJobRecord.source_id == source_id,
                SourceSyncJobRecord.status.in_(
                    (
                        SyncJobStatus.PENDING.value,
                        SyncJobStatus.RETRY_SCHEDULED.value,
                    )
                ),
                SourceSyncJobRecord.available_at <= now,
            )
            .order_by(
                SourceSyncJobRecord.available_at,
                SourceSyncJobRecord.created_at,
                SourceSyncJobRecord.job_id,
            )
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _job_from_record(record) if record is not None else None

    def expired_leases_for_update(
        self,
        source_id: str,
        now: AwareDatetime,
        *,
        limit: int,
    ) -> list[SourceSyncJob]:
        statement = (
            select(SourceSyncJobRecord)
            .where(
                SourceSyncJobRecord.source_id == source_id,
                SourceSyncJobRecord.status == SyncJobStatus.RUNNING.value,
                SourceSyncJobRecord.leased_until <= now,
            )
            .order_by(SourceSyncJobRecord.leased_until, SourceSyncJobRecord.job_id)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        records = _store_call(lambda: self._session.scalars(statement).all())
        return [_job_from_record(record) for record in records]

    def _flush(self) -> None:
        _store_call(self._session.flush)


class SqlAlchemySourceSyncAttemptRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def save(self, attempt: SourceSyncAttempt) -> None:
        record = _store_call(lambda: self._session.get(SourceSyncAttemptRecord, attempt.attempt_id))
        if record is None:
            record = SourceSyncAttemptRecord(
                attempt_id=attempt.attempt_id,
                job_id=attempt.job_id,
                source_id=attempt.source_id,
                attempt_number=attempt.attempt_number,
                worker_id=attempt.worker_id,
                started_at=attempt.started_at,
                finished_at=attempt.finished_at,
                outcome=attempt.outcome.value,
                remote_requested=attempt.remote_requested,
                remote_succeeded=attempt.remote_succeeded,
                served_from_cache=attempt.served_from_cache,
                data_changed=attempt.data_changed,
                response_sha256=attempt.response_sha256,
                created_count=attempt.created_count,
                updated_count=attempt.updated_count,
                unchanged_count=attempt.unchanged_count,
                error_count=attempt.error_count,
                error_code=attempt.error_code,
                error_message=attempt.error_message,
            )
            self._session.add(record)
        else:
            current = _attempt_from_record(record)
            if current.finished_at is not None and current != attempt:
                raise OperationalConflictError("completed source sync attempt is immutable")
            if (
                current.job_id != attempt.job_id
                or current.attempt_number != attempt.attempt_number
                or current.started_at != attempt.started_at
            ):
                raise OperationalConflictError("source sync attempt identity cannot change")
            record.finished_at = attempt.finished_at
            record.outcome = attempt.outcome.value
            record.remote_requested = attempt.remote_requested
            record.remote_succeeded = attempt.remote_succeeded
            record.served_from_cache = attempt.served_from_cache
            record.data_changed = attempt.data_changed
            record.response_sha256 = attempt.response_sha256
            record.created_count = attempt.created_count
            record.updated_count = attempt.updated_count
            record.unchanged_count = attempt.unchanged_count
            record.error_count = attempt.error_count
            record.error_code = attempt.error_code
            record.error_message = attempt.error_message
        _store_call(self._session.flush)

    def get(self, attempt_id: UUID) -> SourceSyncAttempt | None:
        record = _store_call(lambda: self._session.get(SourceSyncAttemptRecord, attempt_id))
        return _attempt_from_record(record) if record is not None else None

    def list_for_job(self, job_id: UUID) -> list[SourceSyncAttempt]:
        statement = (
            select(SourceSyncAttemptRecord)
            .where(SourceSyncAttemptRecord.job_id == job_id)
            .order_by(SourceSyncAttemptRecord.attempt_number)
        )
        records = _store_call(lambda: self._session.scalars(statement).all())
        return [_attempt_from_record(record) for record in records]


class SqlAlchemyOperationalSourceSyncStateRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def save(self, state: SourceSyncState) -> None:
        record = _store_call(lambda: self._session.get(SourceSyncStateRecord, state.source_id))
        if record is None:
            record = SourceSyncStateRecord(
                source_id=state.source_id,
                last_attempt_at=state.last_attempt_at,
                last_remote_success_at=state.last_remote_success_at,
                last_cache_hit_at=state.last_cache_hit_at,
                last_data_change_at=state.last_data_change_at,
                next_allowed_at=state.next_allowed_at,
                cursor=state.cursor,
                etag=state.etag,
                last_modified=state.last_modified,
                consecutive_failures=state.consecutive_failures,
                last_error_code=state.last_error_code,
                last_job_id=state.last_job_id,
            )
            self._session.add(record)
        else:
            record.last_attempt_at = state.last_attempt_at
            record.last_remote_success_at = state.last_remote_success_at
            record.last_cache_hit_at = state.last_cache_hit_at
            record.last_data_change_at = state.last_data_change_at
            record.next_allowed_at = state.next_allowed_at
            record.cursor = state.cursor
            record.etag = state.etag
            record.last_modified = state.last_modified
            record.consecutive_failures = state.consecutive_failures
            record.last_error_code = state.last_error_code
            record.last_job_id = state.last_job_id
        _store_call(self._session.flush)

    def get(self, source_id: str) -> SourceSyncState | None:
        record = _store_call(lambda: self._session.get(SourceSyncStateRecord, source_id))
        return _state_from_record(record) if record is not None else None

    def get_for_update(self, source_id: str) -> SourceSyncState | None:
        statement = (
            select(SourceSyncStateRecord)
            .where(SourceSyncStateRecord.source_id == source_id)
            .with_for_update()
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _state_from_record(record) if record is not None else None


class SqlAlchemyPublicSourceCacheRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def save(self, entry: PublicSourceBatchCacheEntry) -> None:
        record = _store_call(
            lambda: self._session.get(PublicSourceBatchCacheRecord, entry.cache_key)
        )
        batch_json: dict[str, Any] = entry.batch.model_dump(mode="json")
        if record is None:
            record = PublicSourceBatchCacheRecord(
                cache_key=entry.cache_key,
                source_id=entry.source_id,
                stored_at=entry.stored_at,
                expires_at=entry.expires_at,
                batch=batch_json,
            )
            self._session.add(record)
        else:
            record.source_id = entry.source_id
            record.stored_at = entry.stored_at
            record.expires_at = entry.expires_at
            record.batch = batch_json
        _store_call(self._session.flush)

    def get(self, cache_key: str) -> PublicSourceBatchCacheEntry | None:
        record = _store_call(lambda: self._session.get(PublicSourceBatchCacheRecord, cache_key))
        if record is None:
            return None
        try:
            return PublicSourceBatchCacheEntry(
                cache_key=record.cache_key,
                source_id=record.source_id,
                stored_at=record.stored_at,
                expires_at=record.expires_at,
                batch=PublicCollectionBatch.model_validate(record.batch),
            )
        except ValidationError as error:
            raise OperationalPersistenceError(
                "stored public source cache entry is invalid"
            ) from error

    def purge_expired(self, now: AwareDatetime, *, limit: int) -> int:
        keys_statement = (
            select(PublicSourceBatchCacheRecord.cache_key)
            .where(PublicSourceBatchCacheRecord.expires_at <= now)
            .order_by(
                PublicSourceBatchCacheRecord.expires_at,
                PublicSourceBatchCacheRecord.cache_key,
            )
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        keys = list(_store_call(lambda: self._session.scalars(keys_statement).all()))
        if not keys:
            return 0
        statement = delete(PublicSourceBatchCacheRecord).where(
            PublicSourceBatchCacheRecord.cache_key.in_(keys)
        )
        _store_call(lambda: self._session.execute(statement))
        return len(keys)


class SqlAlchemySourceSyncRetainedBatchRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def save(self, entry: RetainedSourceBatch) -> None:
        record = _store_call(lambda: self._session.get(SourceSyncRetainedBatchRecord, entry.job_id))
        batch_json: dict[str, Any] = entry.batch.model_dump(mode="json")
        if record is None:
            self._session.add(
                SourceSyncRetainedBatchRecord(
                    job_id=entry.job_id,
                    source_id=entry.source_id,
                    stored_at=entry.stored_at,
                    batch=batch_json,
                )
            )
        else:
            record.source_id = entry.source_id
            record.stored_at = entry.stored_at
            record.batch = batch_json
        _store_call(self._session.flush)

    def get(self, job_id: UUID) -> RetainedSourceBatch | None:
        record = _store_call(lambda: self._session.get(SourceSyncRetainedBatchRecord, job_id))
        if record is None:
            return None
        try:
            return RetainedSourceBatch(
                job_id=record.job_id,
                source_id=record.source_id,
                stored_at=record.stored_at,
                batch=PublicCollectionBatch.model_validate(record.batch),
            )
        except ValidationError as error:
            raise OperationalPersistenceError("stored retained batch is invalid") from error

    def delete(self, job_id: UUID) -> None:
        statement = delete(SourceSyncRetainedBatchRecord).where(
            SourceSyncRetainedBatchRecord.job_id == job_id
        )
        _store_call(lambda: self._session.execute(statement))

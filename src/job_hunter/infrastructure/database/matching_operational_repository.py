"""PostgreSQL repositories for asynchronous matching re-evaluation jobs."""

from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

from pydantic import AwareDatetime, ValidationError
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from job_hunter.application.operational_errors import (
    OperationalConflictError,
    OperationalPersistenceError,
)
from job_hunter.domain.catalog import CatalogScope
from job_hunter.domain.matching import MatchInvalidationCause
from job_hunter.domain.matching_operations import (
    MatchReevaluationAttempt,
    MatchReevaluationAttemptOutcome,
    MatchReevaluationJob,
)
from job_hunter.domain.operations import OperationalJobStatus
from job_hunter.infrastructure.database.matching_operational_models import (
    MatchReevaluationAttemptRecord,
    MatchReevaluationJobRecord,
)


def _store_call[ResultT](operation: Callable[[], ResultT]) -> ResultT:
    try:
        return operation()
    except IntegrityError as error:
        raise OperationalConflictError(
            "matching operational data violates a persistence invariant"
        ) from error
    except SQLAlchemyError as error:
        raise OperationalPersistenceError("matching operational store failed") from error


def _scope(scope_key: str, user_id: UUID) -> CatalogScope:
    if scope_key == "shared":
        return CatalogScope.shared()
    if scope_key == f"user:{user_id}":
        return CatalogScope.private(user_id)
    raise OperationalPersistenceError("stored matching job scope is invalid")


def _job_from_record(record: MatchReevaluationJobRecord) -> MatchReevaluationJob:
    try:
        return MatchReevaluationJob(
            job_id=record.job_id,
            idempotency_key=record.idempotency_key,
            match_id=record.match_id,
            user_id=record.user_id,
            opportunity_id=record.opportunity_id,
            opportunity_scope=_scope(record.opportunity_scope_key, record.user_id),
            previous_evaluation_id=record.previous_evaluation_id,
            expected_dependency_sha256=record.expected_dependency_sha256,
            causes=tuple(MatchInvalidationCause(item) for item in record.causes),
            status=OperationalJobStatus(record.status),
            available_at=record.available_at,
            attempt_count=record.attempt_count,
            max_attempts=record.max_attempts,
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
        raise OperationalPersistenceError("stored matching job is invalid") from error


def _attempt_from_record(
    record: MatchReevaluationAttemptRecord,
) -> MatchReevaluationAttempt:
    try:
        return MatchReevaluationAttempt(
            attempt_id=record.attempt_id,
            job_id=record.job_id,
            user_id=record.user_id,
            opportunity_id=record.opportunity_id,
            attempt_number=record.attempt_number,
            worker_id=record.worker_id,
            started_at=record.started_at,
            finished_at=record.finished_at,
            outcome=MatchReevaluationAttemptOutcome(record.outcome),
            actual_dependency_sha256=record.actual_dependency_sha256,
            actual_causes=tuple(MatchInvalidationCause(item) for item in record.actual_causes),
            evaluation_id=record.evaluation_id,
            evaluation_created=record.evaluation_created,
            error_code=record.error_code,
            error_message=record.error_message,
        )
    except (ValidationError, ValueError) as error:
        raise OperationalPersistenceError("stored matching attempt is invalid") from error


class SqlAlchemyMatchReevaluationJobRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def lock_identity(self, user_id: UUID, opportunity_id: UUID) -> None:
        identity = f"matching-reevaluation:{user_id}:{opportunity_id}"
        statement = text("SELECT pg_advisory_xact_lock(hashtextextended(:identity, 0))")
        _store_call(lambda: self._session.execute(statement, {"identity": identity}))

    def save(self, job: MatchReevaluationJob) -> None:
        record = _store_call(lambda: self._session.get(MatchReevaluationJobRecord, job.job_id))
        if record is None:
            record = MatchReevaluationJobRecord(
                job_id=job.job_id,
                idempotency_key=job.idempotency_key,
                match_id=job.match_id,
                user_id=job.user_id,
                opportunity_id=job.opportunity_id,
                opportunity_scope_key=job.opportunity_scope.key,
                previous_evaluation_id=job.previous_evaluation_id,
                expected_dependency_sha256=job.expected_dependency_sha256,
                causes=[item.value for item in job.causes],
                status=job.status.value,
                available_at=job.available_at,
                attempt_count=job.attempt_count,
                max_attempts=job.max_attempts,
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
                or current.match_id != job.match_id
                or current.user_id != job.user_id
                or current.opportunity_id != job.opportunity_id
                or current.opportunity_scope != job.opportunity_scope
                or current.previous_evaluation_id != job.previous_evaluation_id
                or current.expected_dependency_sha256 != job.expected_dependency_sha256
                or current.causes != job.causes
                or current.created_at != job.created_at
            ):
                raise OperationalConflictError("matching job identity cannot change")
            record.status = job.status.value
            record.available_at = job.available_at
            record.attempt_count = job.attempt_count
            record.max_attempts = job.max_attempts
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
        _store_call(self._session.flush)

    def get(self, job_id: UUID) -> MatchReevaluationJob | None:
        record = _store_call(lambda: self._session.get(MatchReevaluationJobRecord, job_id))
        return _job_from_record(record) if record is not None else None

    def get_for_update(self, job_id: UUID) -> MatchReevaluationJob | None:
        statement = (
            select(MatchReevaluationJobRecord)
            .where(MatchReevaluationJobRecord.job_id == job_id)
            .with_for_update()
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _job_from_record(record) if record is not None else None

    def get_by_idempotency_key(
        self,
        idempotency_key: str,
    ) -> MatchReevaluationJob | None:
        statement = select(MatchReevaluationJobRecord).where(
            MatchReevaluationJobRecord.idempotency_key == idempotency_key
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _job_from_record(record) if record is not None else None

    def get_active(
        self,
        user_id: UUID,
        opportunity_id: UUID,
    ) -> MatchReevaluationJob | None:
        statement = (
            select(MatchReevaluationJobRecord)
            .where(
                MatchReevaluationJobRecord.user_id == user_id,
                MatchReevaluationJobRecord.opportunity_id == opportunity_id,
                MatchReevaluationJobRecord.status.in_(
                    (
                        OperationalJobStatus.PENDING.value,
                        OperationalJobStatus.RUNNING.value,
                        OperationalJobStatus.RETRY_SCHEDULED.value,
                    )
                ),
            )
            .order_by(
                MatchReevaluationJobRecord.created_at,
                MatchReevaluationJobRecord.job_id,
            )
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _job_from_record(record) if record is not None else None

    def next_available_for_update(
        self,
        now: AwareDatetime,
        *,
        user_id: UUID | None,
    ) -> MatchReevaluationJob | None:
        statement = select(MatchReevaluationJobRecord).where(
            MatchReevaluationJobRecord.status.in_(
                (
                    OperationalJobStatus.PENDING.value,
                    OperationalJobStatus.RETRY_SCHEDULED.value,
                )
            ),
            MatchReevaluationJobRecord.available_at <= now,
        )
        if user_id is not None:
            statement = statement.where(MatchReevaluationJobRecord.user_id == user_id)
        statement = (
            statement.order_by(
                MatchReevaluationJobRecord.available_at,
                MatchReevaluationJobRecord.created_at,
                MatchReevaluationJobRecord.job_id,
            )
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _job_from_record(record) if record is not None else None

    def expired_leases_for_update(
        self,
        now: AwareDatetime,
        *,
        user_id: UUID | None,
        limit: int,
    ) -> list[MatchReevaluationJob]:
        statement = select(MatchReevaluationJobRecord).where(
            MatchReevaluationJobRecord.status == OperationalJobStatus.RUNNING.value,
            MatchReevaluationJobRecord.leased_until <= now,
        )
        if user_id is not None:
            statement = statement.where(MatchReevaluationJobRecord.user_id == user_id)
        statement = (
            statement.order_by(
                MatchReevaluationJobRecord.leased_until,
                MatchReevaluationJobRecord.job_id,
            )
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        records = _store_call(lambda: self._session.scalars(statement).all())
        return [_job_from_record(record) for record in records]


class SqlAlchemyMatchReevaluationAttemptRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def save(self, attempt: MatchReevaluationAttempt) -> None:
        record = _store_call(
            lambda: self._session.get(
                MatchReevaluationAttemptRecord,
                attempt.attempt_id,
            )
        )
        if record is None:
            record = MatchReevaluationAttemptRecord(
                attempt_id=attempt.attempt_id,
                job_id=attempt.job_id,
                user_id=attempt.user_id,
                opportunity_id=attempt.opportunity_id,
                attempt_number=attempt.attempt_number,
                worker_id=attempt.worker_id,
                started_at=attempt.started_at,
                finished_at=attempt.finished_at,
                outcome=attempt.outcome.value,
                actual_dependency_sha256=attempt.actual_dependency_sha256,
                actual_causes=[item.value for item in attempt.actual_causes],
                evaluation_id=attempt.evaluation_id,
                evaluation_created=attempt.evaluation_created,
                error_code=attempt.error_code,
                error_message=attempt.error_message,
            )
            self._session.add(record)
        else:
            current = _attempt_from_record(record)
            if current.finished_at is not None and current != attempt:
                raise OperationalConflictError("completed matching attempt is immutable")
            if (
                current.job_id != attempt.job_id
                or current.user_id != attempt.user_id
                or current.opportunity_id != attempt.opportunity_id
                or current.attempt_number != attempt.attempt_number
                or current.worker_id != attempt.worker_id
                or current.started_at != attempt.started_at
            ):
                raise OperationalConflictError("matching attempt identity cannot change")
            record.finished_at = attempt.finished_at
            record.outcome = attempt.outcome.value
            record.actual_dependency_sha256 = attempt.actual_dependency_sha256
            record.actual_causes = [item.value for item in attempt.actual_causes]
            record.evaluation_id = attempt.evaluation_id
            record.evaluation_created = attempt.evaluation_created
            record.error_code = attempt.error_code
            record.error_message = attempt.error_message
        _store_call(self._session.flush)

    def get(self, attempt_id: UUID) -> MatchReevaluationAttempt | None:
        record = _store_call(lambda: self._session.get(MatchReevaluationAttemptRecord, attempt_id))
        return _attempt_from_record(record) if record is not None else None

    def list_for_job(self, job_id: UUID) -> list[MatchReevaluationAttempt]:
        statement = (
            select(MatchReevaluationAttemptRecord)
            .where(MatchReevaluationAttemptRecord.job_id == job_id)
            .order_by(MatchReevaluationAttemptRecord.attempt_number)
        )
        records = _store_call(lambda: self._session.scalars(statement).all())
        return [_attempt_from_record(record) for record in records]

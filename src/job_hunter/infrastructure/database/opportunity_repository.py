"""SQLAlchemy repository for user opportunity decisions and applications."""

from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from job_hunter.application.opportunity_errors import (
    OpportunityInteractionConflictError,
    OpportunityInteractionDuplicateError,
    OpportunityInteractionPersistenceError,
)
from job_hunter.domain.catalog import CatalogScope
from job_hunter.domain.enums import OpportunityDecision
from job_hunter.domain.user_opportunities import (
    ManualApplication,
    OpportunityStateChange,
    UserOpportunityState,
)
from job_hunter.infrastructure.database.errors import (
    raise_opportunity_interaction_store_error,
)
from job_hunter.infrastructure.database.opportunity_models import (
    ManualApplicationRecord,
    UserOpportunityStateChangeRecord,
    UserOpportunityStateRecord,
)


def _store_call[ResultT](operation: Callable[[], ResultT]) -> ResultT:
    try:
        return operation()
    except SQLAlchemyError as error:
        raise_opportunity_interaction_store_error(error)


def _scope(scope_key: str, user_id: UUID) -> CatalogScope:
    if scope_key == "shared":
        return CatalogScope.shared()
    if scope_key == f"user:{user_id}":
        return CatalogScope.private(user_id)
    raise OpportunityInteractionPersistenceError("stored opportunity interaction scope is invalid")


def _state_from_record(record: UserOpportunityStateRecord) -> UserOpportunityState:
    try:
        return UserOpportunityState(
            state_id=record.state_id,
            user_id=record.user_id,
            opportunity_id=record.opportunity_id,
            opportunity_scope=_scope(record.opportunity_scope_key, record.user_id),
            decision=OpportunityDecision(record.decision),
            revision=record.revision,
            last_change_id=record.last_change_id,
            created_at=record.created_at,
            updated_at=record.updated_at,
        )
    except (ValidationError, ValueError) as error:
        raise OpportunityInteractionPersistenceError(
            "stored opportunity state is invalid"
        ) from error


def _change_from_record(
    record: UserOpportunityStateChangeRecord,
) -> OpportunityStateChange:
    try:
        return OpportunityStateChange(
            change_id=record.change_id,
            change_request_id=record.change_request_id,
            state_id=record.state_id,
            user_id=record.user_id,
            opportunity_id=record.opportunity_id,
            opportunity_scope=_scope(record.opportunity_scope_key, record.user_id),
            previous_decision=(
                OpportunityDecision(record.previous_decision)
                if record.previous_decision is not None
                else None
            ),
            new_decision=OpportunityDecision(record.new_decision),
            resulting_revision=record.resulting_revision,
            changed_at=record.changed_at,
            actor=record.actor,
            reason=record.reason,
        )
    except (ValidationError, ValueError) as error:
        raise OpportunityInteractionPersistenceError(
            "stored opportunity state change is invalid"
        ) from error


def _application_from_record(record: ManualApplicationRecord) -> ManualApplication:
    try:
        return ManualApplication(
            application_id=record.application_id,
            application_request_id=record.application_request_id,
            user_id=record.user_id,
            opportunity_id=record.opportunity_id,
            opportunity_scope=_scope(record.opportunity_scope_key, record.user_id),
            source_posting_id=record.source_posting_id,
            applied_at=record.applied_at,
            recorded_at=record.recorded_at,
            actor=record.actor,
            note=record.note,
        )
    except (ValidationError, ValueError) as error:
        raise OpportunityInteractionPersistenceError(
            "stored manual application is invalid"
        ) from error


class SqlAlchemyOpportunityInteractionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def lock_identity(self, user_id: UUID, opportunity_id: UUID) -> None:
        identity = f"interaction:{user_id}:{opportunity_id}"
        statement = select(func.pg_advisory_xact_lock(func.hashtextextended(identity, 0)))
        _store_call(lambda: self._session.scalar(statement))

    def save_state(self, state: UserOpportunityState) -> None:
        identity_statement = select(UserOpportunityStateRecord.state_id).where(
            UserOpportunityStateRecord.user_id == state.user_id,
            UserOpportunityStateRecord.opportunity_id == state.opportunity_id,
        )
        identity_owner = _store_call(lambda: self._session.scalar(identity_statement))
        if identity_owner is not None and identity_owner != state.state_id:
            raise OpportunityInteractionDuplicateError(
                "user and opportunity already identify another state"
            )
        record = _store_call(lambda: self._session.get(UserOpportunityStateRecord, state.state_id))
        if record is None:
            if state.revision != 1:
                raise OpportunityInteractionConflictError("new state must start at revision one")
            self._session.add(
                UserOpportunityStateRecord(
                    state_id=state.state_id,
                    user_id=state.user_id,
                    opportunity_id=state.opportunity_id,
                    opportunity_scope_key=state.opportunity_scope.key,
                    decision=state.decision.value,
                    revision=state.revision,
                    last_change_id=state.last_change_id,
                    created_at=state.created_at,
                    updated_at=state.updated_at,
                )
            )
        else:
            current = _state_from_record(record)
            if (
                current.user_id != state.user_id
                or current.opportunity_id != state.opportunity_id
                or current.opportunity_scope != state.opportunity_scope
            ):
                raise OpportunityInteractionConflictError(
                    "state ownership, opportunity and scope cannot be changed"
                )
            if state.revision != current.revision + 1:
                raise OpportunityInteractionConflictError("state revision must increase by one")
            if state.updated_at < current.updated_at:
                raise OpportunityInteractionConflictError("state update time cannot move backwards")
            record.decision = state.decision.value
            record.revision = state.revision
            record.last_change_id = state.last_change_id
            record.updated_at = state.updated_at
        self._flush()

    def get_state(
        self,
        user_id: UUID,
        opportunity_id: UUID,
    ) -> UserOpportunityState | None:
        statement = select(UserOpportunityStateRecord).where(
            UserOpportunityStateRecord.user_id == user_id,
            UserOpportunityStateRecord.opportunity_id == opportunity_id,
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _state_from_record(record) if record is not None else None

    def save_change(self, change: OpportunityStateChange) -> None:
        existing = _store_call(
            lambda: self._session.get(
                UserOpportunityStateChangeRecord,
                change.change_id,
            )
        )
        if existing is not None:
            if _change_from_record(existing) == change:
                return
            raise OpportunityInteractionConflictError("state change identifier cannot be reused")
        self._session.add(
            UserOpportunityStateChangeRecord(
                change_id=change.change_id,
                change_request_id=change.change_request_id,
                state_id=change.state_id,
                user_id=change.user_id,
                opportunity_id=change.opportunity_id,
                opportunity_scope_key=change.opportunity_scope.key,
                previous_decision=(
                    change.previous_decision.value if change.previous_decision is not None else None
                ),
                new_decision=change.new_decision.value,
                resulting_revision=change.resulting_revision,
                changed_at=change.changed_at,
                actor=change.actor,
                reason=change.reason,
            )
        )
        self._flush()

    def get_change_by_request(
        self,
        user_id: UUID,
        change_request_id: UUID,
    ) -> OpportunityStateChange | None:
        statement = select(UserOpportunityStateChangeRecord).where(
            UserOpportunityStateChangeRecord.user_id == user_id,
            UserOpportunityStateChangeRecord.change_request_id == change_request_id,
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _change_from_record(record) if record is not None else None

    def list_changes(
        self,
        user_id: UUID,
        opportunity_id: UUID,
    ) -> list[OpportunityStateChange]:
        statement = (
            select(UserOpportunityStateChangeRecord)
            .where(
                UserOpportunityStateChangeRecord.user_id == user_id,
                UserOpportunityStateChangeRecord.opportunity_id == opportunity_id,
            )
            .order_by(
                UserOpportunityStateChangeRecord.changed_at,
                UserOpportunityStateChangeRecord.change_id,
            )
        )
        records = _store_call(lambda: self._session.scalars(statement).all())
        return [_change_from_record(record) for record in records]

    def save_application(self, application: ManualApplication) -> None:
        existing = _store_call(
            lambda: self._session.get(
                ManualApplicationRecord,
                application.application_id,
            )
        )
        if existing is not None:
            if _application_from_record(existing) == application:
                return
            raise OpportunityInteractionConflictError("application identifier cannot be reused")
        self._session.add(
            ManualApplicationRecord(
                application_id=application.application_id,
                application_request_id=application.application_request_id,
                user_id=application.user_id,
                opportunity_id=application.opportunity_id,
                opportunity_scope_key=application.opportunity_scope.key,
                source_posting_id=application.source_posting_id,
                applied_at=application.applied_at,
                recorded_at=application.recorded_at,
                actor=application.actor,
                note=application.note,
            )
        )
        self._flush()

    def get_application_by_request(
        self,
        user_id: UUID,
        application_request_id: UUID,
    ) -> ManualApplication | None:
        statement = select(ManualApplicationRecord).where(
            ManualApplicationRecord.user_id == user_id,
            ManualApplicationRecord.application_request_id == application_request_id,
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _application_from_record(record) if record is not None else None

    def get_application_by_channel(
        self,
        user_id: UUID,
        opportunity_id: UUID,
        source_posting_id: UUID,
    ) -> ManualApplication | None:
        statement = select(ManualApplicationRecord).where(
            ManualApplicationRecord.user_id == user_id,
            ManualApplicationRecord.opportunity_id == opportunity_id,
            ManualApplicationRecord.source_posting_id == source_posting_id,
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _application_from_record(record) if record is not None else None

    def list_applications(
        self,
        user_id: UUID,
        opportunity_id: UUID,
    ) -> list[ManualApplication]:
        statement = (
            select(ManualApplicationRecord)
            .where(
                ManualApplicationRecord.user_id == user_id,
                ManualApplicationRecord.opportunity_id == opportunity_id,
            )
            .order_by(
                ManualApplicationRecord.applied_at,
                ManualApplicationRecord.application_id,
            )
        )
        records = _store_call(lambda: self._session.scalars(statement).all())
        return [_application_from_record(record) for record in records]

    def _flush(self) -> None:
        try:
            self._session.flush()
        except SQLAlchemyError as error:
            raise_opportunity_interaction_store_error(error)

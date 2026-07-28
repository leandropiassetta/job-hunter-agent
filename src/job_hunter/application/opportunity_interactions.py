"""Transactional use cases for personal opportunity decisions and applications."""

from __future__ import annotations

from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import AwareDatetime, ConfigDict, Field

from job_hunter.application.opportunity_errors import (
    OpportunityInteractionConflictError,
    OpportunityInteractionNotFoundError,
    OpportunityInteractionReferenceError,
)
from job_hunter.application.opportunity_repository import (
    OpportunityInteractionRepository,
)
from job_hunter.application.opportunity_uow import (
    OpportunityInteractionUnitOfWork,
    OpportunityInteractionUnitOfWorkFactory,
)
from job_hunter.domain.catalog import CatalogScope, Opportunity
from job_hunter.domain.enums import OpportunityDecision
from job_hunter.domain.models import DomainModel, NonEmptyString
from job_hunter.domain.user_opportunities import (
    ManualApplication,
    OpportunityStateChange,
    UserOpportunityState,
)


class ImmutableInteractionCommand(DomainModel):
    model_config = ConfigDict(frozen=True)


class SetOpportunityDecisionCommand(ImmutableInteractionCommand):
    change_request_id: UUID
    user_id: UUID
    opportunity_id: UUID
    opportunity_scope: CatalogScope
    decision: OpportunityDecision
    expected_revision: int = Field(ge=0)
    changed_at: AwareDatetime
    actor: NonEmptyString
    reason: str | None = None


class OpportunityDecisionResult(ImmutableInteractionCommand):
    user_id: UUID
    opportunity_id: UUID
    decision: OpportunityDecision
    revision: int = Field(ge=0)
    change: OpportunityStateChange | None = None
    created: bool


class RecordManualApplicationCommand(ImmutableInteractionCommand):
    application_request_id: UUID
    user_id: UUID
    opportunity_id: UUID
    opportunity_scope: CatalogScope
    source_posting_id: UUID
    applied_at: AwareDatetime
    recorded_at: AwareDatetime
    actor: NonEmptyString
    note: str | None = None


class ManualApplicationResult(ImmutableInteractionCommand):
    application: ManualApplication
    created: bool


class OpportunityInteractionService:
    def __init__(
        self,
        unit_of_work_factory: OpportunityInteractionUnitOfWorkFactory,
    ) -> None:
        self._unit_of_work_factory = unit_of_work_factory

    def set_decision(
        self,
        command: SetOpportunityDecisionCommand,
    ) -> OpportunityDecisionResult:
        self._validate_scope(command.user_id, command.opportunity_scope)
        with self._unit_of_work_factory() as unit_of_work:
            unit_of_work.interactions.lock_identity(
                command.user_id,
                command.opportunity_id,
            )
            existing_change = unit_of_work.interactions.get_change_by_request(
                command.user_id,
                command.change_request_id,
            )
            if existing_change is not None:
                return self._existing_change_result(
                    unit_of_work.interactions,
                    command,
                    existing_change,
                )
            self._require_context(unit_of_work, command)
            current = unit_of_work.interactions.get_state(
                command.user_id,
                command.opportunity_id,
            )
            current_revision = current.revision if current is not None else 0
            current_decision = current.decision if current is not None else OpportunityDecision.NEW
            if command.expected_revision != current_revision:
                raise OpportunityInteractionConflictError("opportunity decision revision is stale")
            if command.decision is current_decision:
                return OpportunityDecisionResult(
                    user_id=command.user_id,
                    opportunity_id=command.opportunity_id,
                    decision=current_decision,
                    revision=current_revision,
                    created=False,
                )

            state_id = (
                current.state_id
                if current is not None
                else _state_id(command.user_id, command.opportunity_id)
            )
            change = OpportunityStateChange(
                change_request_id=command.change_request_id,
                state_id=state_id,
                user_id=command.user_id,
                opportunity_id=command.opportunity_id,
                opportunity_scope=command.opportunity_scope,
                previous_decision=current_decision,
                new_decision=command.decision,
                resulting_revision=current_revision + 1,
                changed_at=command.changed_at,
                actor=command.actor,
                reason=command.reason,
            )
            state = UserOpportunityState(
                state_id=state_id,
                user_id=command.user_id,
                opportunity_id=command.opportunity_id,
                opportunity_scope=command.opportunity_scope,
                decision=command.decision,
                revision=current_revision + 1,
                last_change_id=change.change_id,
                created_at=(current.created_at if current is not None else command.changed_at),
                updated_at=command.changed_at,
            )
            unit_of_work.interactions.save_state(state)
            unit_of_work.interactions.save_change(change)
            unit_of_work.commit()
            return OpportunityDecisionResult(
                user_id=command.user_id,
                opportunity_id=command.opportunity_id,
                decision=state.decision,
                revision=state.revision,
                change=change,
                created=True,
            )

    def record_manual_application(
        self,
        command: RecordManualApplicationCommand,
    ) -> ManualApplicationResult:
        self._validate_scope(command.user_id, command.opportunity_scope)
        with self._unit_of_work_factory() as unit_of_work:
            unit_of_work.interactions.lock_identity(
                command.user_id,
                command.opportunity_id,
            )
            existing_request = unit_of_work.interactions.get_application_by_request(
                command.user_id,
                command.application_request_id,
            )
            if existing_request is not None:
                self._validate_application_retry(command, existing_request)
                return ManualApplicationResult(
                    application=existing_request,
                    created=False,
                )
            opportunity = self._require_context(unit_of_work, command)
            if command.source_posting_id not in opportunity.source_posting_ids:
                raise OpportunityInteractionReferenceError(
                    "application channel does not belong to the opportunity"
                )
            existing_channel = unit_of_work.interactions.get_application_by_channel(
                command.user_id,
                command.opportunity_id,
                command.source_posting_id,
            )
            if existing_channel is not None:
                return ManualApplicationResult(
                    application=existing_channel,
                    created=False,
                )
            application = ManualApplication(
                application_request_id=command.application_request_id,
                user_id=command.user_id,
                opportunity_id=command.opportunity_id,
                opportunity_scope=command.opportunity_scope,
                source_posting_id=command.source_posting_id,
                applied_at=command.applied_at,
                recorded_at=command.recorded_at,
                actor=command.actor,
                note=command.note,
            )
            unit_of_work.interactions.save_application(application)
            unit_of_work.commit()
            return ManualApplicationResult(application=application, created=True)

    @staticmethod
    def _validate_scope(user_id: UUID, scope: CatalogScope) -> None:
        if scope.owner_user_id not in {None, user_id}:
            raise OpportunityInteractionReferenceError(
                "interaction cannot access another user's private opportunity"
            )

    @staticmethod
    def _require_context(
        unit_of_work: OpportunityInteractionUnitOfWork,
        command: SetOpportunityDecisionCommand | RecordManualApplicationCommand,
    ) -> Opportunity:
        if unit_of_work.profiles.get_user(command.user_id) is None:
            raise OpportunityInteractionNotFoundError("interaction user was not found")
        opportunity = unit_of_work.catalog.get_opportunity(
            command.opportunity_scope,
            command.opportunity_id,
        )
        if opportunity is None:
            raise OpportunityInteractionNotFoundError("interaction opportunity was not found")
        return opportunity

    @staticmethod
    def _existing_change_result(
        repository: OpportunityInteractionRepository,
        command: SetOpportunityDecisionCommand,
        change: OpportunityStateChange,
    ) -> OpportunityDecisionResult:
        if (
            change.opportunity_id != command.opportunity_id
            or change.opportunity_scope != command.opportunity_scope
            or change.new_decision is not command.decision
        ):
            raise OpportunityInteractionConflictError(
                "change request identifier was reused with different input"
            )
        current = repository.get_state(command.user_id, command.opportunity_id)
        if current is None:
            raise OpportunityInteractionReferenceError(
                "idempotent state change has no current state"
            )
        return OpportunityDecisionResult(
            user_id=command.user_id,
            opportunity_id=command.opportunity_id,
            decision=change.new_decision,
            revision=change.resulting_revision,
            change=change,
            created=False,
        )

    @staticmethod
    def _validate_application_retry(
        command: RecordManualApplicationCommand,
        application: ManualApplication,
    ) -> None:
        if (
            application.opportunity_id != command.opportunity_id
            or application.opportunity_scope != command.opportunity_scope
            or application.source_posting_id != command.source_posting_id
            or application.applied_at != command.applied_at
            or application.actor != command.actor
            or application.note != command.note
        ):
            raise OpportunityInteractionConflictError(
                "application request identifier was reused with different input"
            )


def _state_id(user_id: UUID, opportunity_id: UUID) -> UUID:
    return uuid5(
        NAMESPACE_URL,
        f"job-hunter:opportunity-state:{user_id}:{opportunity_id}",
    )

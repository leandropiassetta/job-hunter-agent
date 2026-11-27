"""Transactional in-memory adapter for user opportunity interactions."""

from __future__ import annotations

from copy import deepcopy
from types import TracebackType
from uuid import UUID

from job_hunter.application.opportunity_errors import (
    OpportunityInteractionConflictError,
    OpportunityInteractionDuplicateError,
    OpportunityInteractionReferenceError,
)
from job_hunter.application.opportunity_repository import (
    OpportunityInteractionRepository,
)
from job_hunter.application.opportunity_uow import (
    OpportunityInteractionUnitOfWork,
)
from job_hunter.application.profile_repository import ProfileRepository
from job_hunter.application.repositories import JobCatalogRepository
from job_hunter.domain.user_opportunities import (
    ManualApplication,
    OpportunityStateChange,
    UserOpportunityState,
)
from job_hunter.infrastructure.memory_repositories import InMemoryJobCatalogRepository
from job_hunter.infrastructure.profile_memory_repository import InMemoryProfileRepository


class InMemoryOpportunityInteractionRepository:
    def __init__(self) -> None:
        self._states: dict[UUID, UserOpportunityState] = {}
        self._state_ids_by_identity: dict[tuple[UUID, UUID], UUID] = {}
        self._changes: dict[UUID, OpportunityStateChange] = {}
        self._change_ids_by_request: dict[tuple[UUID, UUID], UUID] = {}
        self._applications: dict[UUID, ManualApplication] = {}
        self._application_ids_by_request: dict[tuple[UUID, UUID], UUID] = {}
        self._application_ids_by_channel: dict[tuple[UUID, UUID, UUID], UUID] = {}

    def lock_identity(self, user_id: UUID, opportunity_id: UUID) -> None:
        """No-op because the in-memory Unit of Work has one writer."""

    def save_state(self, state: UserOpportunityState) -> None:
        key = (state.user_id, state.opportunity_id)
        key_owner = self._state_ids_by_identity.get(key)
        if key_owner is not None and key_owner != state.state_id:
            raise OpportunityInteractionDuplicateError(
                "user and opportunity already identify another state"
            )
        existing = self._states.get(state.state_id)
        if existing is not None:
            if (
                existing.user_id != state.user_id
                or existing.opportunity_id != state.opportunity_id
                or existing.opportunity_scope != state.opportunity_scope
            ):
                raise OpportunityInteractionConflictError(
                    "state ownership, opportunity and scope cannot be changed"
                )
            if state.revision != existing.revision + 1:
                raise OpportunityInteractionConflictError("state revision must increase by one")
            if state.updated_at < existing.updated_at:
                raise OpportunityInteractionConflictError("state update time cannot move backwards")
        elif state.revision != 1:
            raise OpportunityInteractionConflictError("new state must start at revision one")
        self._state_ids_by_identity[key] = state.state_id
        self._states[state.state_id] = state.model_copy(deep=True)

    def get_state(
        self,
        user_id: UUID,
        opportunity_id: UUID,
    ) -> UserOpportunityState | None:
        state_id = self._state_ids_by_identity.get((user_id, opportunity_id))
        if state_id is None:
            return None
        return self._states[state_id].model_copy(deep=True)

    def save_change(self, change: OpportunityStateChange) -> None:
        existing = self._changes.get(change.change_id)
        if existing is not None:
            if existing == change:
                return
            raise OpportunityInteractionConflictError("state change identifier cannot be reused")
        request_key = (change.user_id, change.change_request_id)
        request_owner = self._change_ids_by_request.get(request_key)
        if request_owner is not None and request_owner != change.change_id:
            raise OpportunityInteractionDuplicateError("state change request already exists")
        state = self._states.get(change.state_id)
        if state is None or (
            state.user_id != change.user_id
            or state.opportunity_id != change.opportunity_id
            or state.opportunity_scope != change.opportunity_scope
            or state.last_change_id != change.change_id
            or state.revision != change.resulting_revision
        ):
            raise OpportunityInteractionReferenceError(
                "state change does not match its current state"
            )
        self._changes[change.change_id] = change.model_copy(deep=True)
        self._change_ids_by_request[request_key] = change.change_id

    def get_change_by_request(
        self,
        user_id: UUID,
        change_request_id: UUID,
    ) -> OpportunityStateChange | None:
        change_id = self._change_ids_by_request.get((user_id, change_request_id))
        if change_id is None:
            return None
        return self._changes[change_id].model_copy(deep=True)

    def list_changes(
        self,
        user_id: UUID,
        opportunity_id: UUID,
    ) -> list[OpportunityStateChange]:
        values = [
            item
            for item in self._changes.values()
            if item.user_id == user_id and item.opportunity_id == opportunity_id
        ]
        return [
            item.model_copy(deep=True)
            for item in sorted(
                values,
                key=lambda item: (item.changed_at, str(item.change_id)),
            )
        ]

    def save_application(self, application: ManualApplication) -> None:
        existing = self._applications.get(application.application_id)
        if existing is not None:
            if existing == application:
                return
            raise OpportunityInteractionConflictError("application identifier cannot be reused")
        request_key = (application.user_id, application.application_request_id)
        request_owner = self._application_ids_by_request.get(request_key)
        if request_owner is not None and request_owner != application.application_id:
            raise OpportunityInteractionDuplicateError("application request already exists")
        channel_key = (
            application.user_id,
            application.opportunity_id,
            application.source_posting_id,
        )
        channel_owner = self._application_ids_by_channel.get(channel_key)
        if channel_owner is not None and channel_owner != application.application_id:
            raise OpportunityInteractionDuplicateError("application channel already exists")
        self._applications[application.application_id] = application.model_copy(deep=True)
        self._application_ids_by_request[request_key] = application.application_id
        self._application_ids_by_channel[channel_key] = application.application_id

    def get_application_by_request(
        self,
        user_id: UUID,
        application_request_id: UUID,
    ) -> ManualApplication | None:
        application_id = self._application_ids_by_request.get((user_id, application_request_id))
        if application_id is None:
            return None
        return self._applications[application_id].model_copy(deep=True)

    def get_application_by_channel(
        self,
        user_id: UUID,
        opportunity_id: UUID,
        source_posting_id: UUID,
    ) -> ManualApplication | None:
        application_id = self._application_ids_by_channel.get(
            (user_id, opportunity_id, source_posting_id)
        )
        if application_id is None:
            return None
        return self._applications[application_id].model_copy(deep=True)

    def list_applications(
        self,
        user_id: UUID,
        opportunity_id: UUID,
    ) -> list[ManualApplication]:
        values = [
            item
            for item in self._applications.values()
            if item.user_id == user_id and item.opportunity_id == opportunity_id
        ]
        return [
            item.model_copy(deep=True)
            for item in sorted(
                values,
                key=lambda item: (item.applied_at, str(item.application_id)),
            )
        ]

    def _clone(self) -> InMemoryOpportunityInteractionRepository:
        clone = InMemoryOpportunityInteractionRepository()
        clone._states = deepcopy(self._states)
        clone._state_ids_by_identity = deepcopy(self._state_ids_by_identity)
        clone._changes = deepcopy(self._changes)
        clone._change_ids_by_request = deepcopy(self._change_ids_by_request)
        clone._applications = deepcopy(self._applications)
        clone._application_ids_by_request = deepcopy(self._application_ids_by_request)
        clone._application_ids_by_channel = deepcopy(self._application_ids_by_channel)
        return clone

    def _replace_from(self, source: InMemoryOpportunityInteractionRepository) -> None:
        self._states = deepcopy(source._states)
        self._state_ids_by_identity = deepcopy(source._state_ids_by_identity)
        self._changes = deepcopy(source._changes)
        self._change_ids_by_request = deepcopy(source._change_ids_by_request)
        self._applications = deepcopy(source._applications)
        self._application_ids_by_request = deepcopy(source._application_ids_by_request)
        self._application_ids_by_channel = deepcopy(source._application_ids_by_channel)


class InMemoryOpportunityInteractionUnitOfWork:
    profiles: ProfileRepository
    catalog: JobCatalogRepository
    interactions: OpportunityInteractionRepository

    def __init__(
        self,
        committed_profiles: InMemoryProfileRepository,
        committed_catalog: InMemoryJobCatalogRepository,
        committed_interactions: InMemoryOpportunityInteractionRepository,
    ) -> None:
        self._committed_profiles = committed_profiles
        self._committed_catalog = committed_catalog
        self._committed_interactions = committed_interactions
        self.profiles = committed_profiles._clone()
        self.catalog = committed_catalog._clone()
        self.interactions = committed_interactions._clone()
        self._entered = False
        self._committed = False

    def __enter__(self) -> InMemoryOpportunityInteractionUnitOfWork:
        self.profiles = self._committed_profiles._clone()
        self.catalog = self._committed_catalog._clone()
        self.interactions = self._committed_interactions._clone()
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
            raise RuntimeError("Interaction Unit of Work must be entered before commit")
        if not isinstance(self.profiles, InMemoryProfileRepository):
            raise RuntimeError("in-memory Interaction Unit of Work requires profile adapter")
        if not isinstance(self.catalog, InMemoryJobCatalogRepository):
            raise RuntimeError("in-memory Interaction Unit of Work requires catalog adapter")
        if not isinstance(
            self.interactions,
            InMemoryOpportunityInteractionRepository,
        ):
            raise RuntimeError("in-memory Interaction Unit of Work requires interaction adapter")
        self._committed_profiles._replace_from(self.profiles)
        self._committed_catalog._replace_from(self.catalog)
        self._committed_interactions._replace_from(self.interactions)
        self._committed = True

    def rollback(self) -> None:
        if self._entered:
            self.profiles = self._committed_profiles._clone()
            self.catalog = self._committed_catalog._clone()
            self.interactions = self._committed_interactions._clone()
        self._committed = False


class InMemoryOpportunityInteractionUnitOfWorkFactory:
    def __init__(
        self,
        profiles: InMemoryProfileRepository | None = None,
        catalog: InMemoryJobCatalogRepository | None = None,
        interactions: InMemoryOpportunityInteractionRepository | None = None,
    ) -> None:
        self.profiles = profiles or InMemoryProfileRepository()
        self.catalog = catalog or InMemoryJobCatalogRepository()
        self.interactions = interactions or InMemoryOpportunityInteractionRepository()

    def __call__(self) -> OpportunityInteractionUnitOfWork:
        return InMemoryOpportunityInteractionUnitOfWork(
            self.profiles,
            self.catalog,
            self.interactions,
        )

"""Minimal tenant-owned decisions and manual application receipts."""

from __future__ import annotations

from typing import Self
from uuid import UUID, uuid4

from pydantic import AwareDatetime, ConfigDict, Field, model_validator

from job_hunter.domain.catalog import CatalogScope
from job_hunter.domain.enums import OpportunityDecision
from job_hunter.domain.models import DomainModel, NonEmptyString


class ImmutableOpportunityRecord(DomainModel):
    model_config = ConfigDict(frozen=True)


class OpportunityStateChange(ImmutableOpportunityRecord):
    change_id: UUID = Field(default_factory=uuid4)
    change_request_id: UUID
    state_id: UUID
    user_id: UUID
    opportunity_id: UUID
    opportunity_scope: CatalogScope
    previous_decision: OpportunityDecision | None
    new_decision: OpportunityDecision
    resulting_revision: int = Field(ge=1)
    changed_at: AwareDatetime
    actor: NonEmptyString
    reason: str | None = None

    @model_validator(mode="after")
    def valid_access_and_transition(self) -> Self:
        owner = self.opportunity_scope.owner_user_id
        if owner is not None and owner != self.user_id:
            raise ValueError("state change cannot access another user's opportunity")
        if self.previous_decision == self.new_decision:
            raise ValueError("state change must alter the decision")
        return self


class UserOpportunityState(DomainModel):
    state_id: UUID
    user_id: UUID
    opportunity_id: UUID
    opportunity_scope: CatalogScope
    decision: OpportunityDecision
    revision: int = Field(ge=1)
    last_change_id: UUID
    created_at: AwareDatetime
    updated_at: AwareDatetime

    @model_validator(mode="after")
    def valid_access_and_timeline(self) -> Self:
        owner = self.opportunity_scope.owner_user_id
        if owner is not None and owner != self.user_id:
            raise ValueError("state cannot access another user's private opportunity")
        if self.updated_at < self.created_at:
            raise ValueError("state update cannot precede creation")
        return self


class ManualApplication(ImmutableOpportunityRecord):
    application_id: UUID = Field(default_factory=uuid4)
    application_request_id: UUID
    user_id: UUID
    opportunity_id: UUID
    opportunity_scope: CatalogScope
    source_posting_id: UUID
    applied_at: AwareDatetime
    recorded_at: AwareDatetime
    actor: NonEmptyString
    note: str | None = None

    @model_validator(mode="after")
    def valid_access_and_timeline(self) -> Self:
        owner = self.opportunity_scope.owner_user_id
        if owner is not None and owner != self.user_id:
            raise ValueError("application cannot access another user's opportunity")
        if self.applied_at > self.recorded_at:
            raise ValueError("manual application cannot be recorded before it happened")
        return self

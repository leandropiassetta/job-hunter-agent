"""Per-user application workflow models with auditable transitions."""

from __future__ import annotations

from uuid import UUID, uuid4

from pydantic import AwareDatetime, ConfigDict, Field, field_validator, model_validator

from job_hunter.domain.enums import (
    ApplicationMode,
    ApplicationStatus,
    HiringStage,
)
from job_hunter.domain.models import DomainModel, NonEmptyString


class ImmutableApplicationRecord(DomainModel):
    model_config = ConfigDict(frozen=True)


class ApplicationTransition(ImmutableApplicationRecord):
    transition_id: UUID = Field(default_factory=uuid4)
    application_id: UUID
    previous_status: ApplicationStatus | None
    new_status: ApplicationStatus
    changed_at: AwareDatetime
    actor_component: NonEmptyString
    reason: NonEmptyString
    evidence_refs: tuple[str, ...] = ()
    execution_id: UUID | None = None
    human_review_required: bool = False

    @field_validator("evidence_refs")
    @classmethod
    def unique_evidence_refs(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        normalized = tuple(item.strip() for item in values if item.strip())
        if len(normalized) != len(set(normalized)):
            raise ValueError("application transition evidence references must be unique")
        return normalized


class Application(DomainModel):
    """Tenant-owned application state, independent from job and cache state."""

    application_id: UUID = Field(default_factory=uuid4)
    user_id: UUID
    opportunity_id: UUID
    source_posting_id: UUID | None = None
    mode: ApplicationMode = ApplicationMode.MANUAL
    status: ApplicationStatus
    hiring_stage: HiringStage = HiringStage.UNKNOWN
    created_at: AwareDatetime
    updated_at: AwareDatetime
    transitions: tuple[ApplicationTransition, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def valid_transition_history(self) -> Application:
        if self.updated_at < self.created_at:
            raise ValueError("application update cannot precede creation")
        if len({item.transition_id for item in self.transitions}) != len(self.transitions):
            raise ValueError("application transition identifiers must be unique")

        previous: ApplicationTransition | None = None
        for transition in self.transitions:
            if transition.application_id != self.application_id:
                raise ValueError("all transitions must belong to the application")
            if previous is None:
                if transition.previous_status is not None:
                    raise ValueError("the first transition cannot have a previous status")
                if transition.changed_at < self.created_at:
                    raise ValueError("the first transition cannot precede application creation")
            else:
                if transition.previous_status != previous.new_status:
                    raise ValueError("application transition chain is inconsistent")
                if transition.changed_at < previous.changed_at:
                    raise ValueError("application transitions must be chronological")
            previous = transition

        latest = self.transitions[-1]
        if latest.new_status != self.status:
            raise ValueError("application status must match the latest transition")
        if latest.changed_at > self.updated_at:
            raise ValueError("application update cannot precede its latest transition")
        return self

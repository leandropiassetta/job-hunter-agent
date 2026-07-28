"""HTTP request and mutation response schemas."""

from __future__ import annotations

from uuid import UUID, uuid4

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from job_hunter.domain.enums import (
    MatchRecommendation,
    OpportunityDecision,
    PriorityLevel,
)


class ApiModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProfileImportResponse(ApiModel):
    user_id: UUID
    resume_version: int = Field(ge=1)
    preference_version: int = Field(ge=1)
    resume_created: bool
    preference_created: bool


class JobImportResponse(ApiModel):
    opportunity_id: UUID
    source_posting_id: UUID
    created: bool


class EvaluateOpportunityRequest(ApiModel):
    request_id: UUID = Field(default_factory=uuid4)


class EvaluateOpportunityResponse(ApiModel):
    evaluation_id: UUID
    score: float = Field(ge=0, le=100)
    priority: PriorityLevel
    recommendation: MatchRecommendation
    created: bool


class SetDecisionRequest(ApiModel):
    request_id: UUID = Field(default_factory=uuid4)
    decision: OpportunityDecision
    expected_revision: int = Field(ge=0)
    reason: str | None = Field(default=None, max_length=2000)


class SetDecisionResponse(ApiModel):
    decision: OpportunityDecision
    revision: int = Field(ge=0)
    created: bool


class RecordManualApplicationRequest(ApiModel):
    request_id: UUID = Field(default_factory=uuid4)
    source_posting_id: UUID
    applied_at: AwareDatetime
    note: str | None = Field(default=None, max_length=4000)


class RecordManualApplicationResponse(ApiModel):
    application_id: UUID
    created: bool

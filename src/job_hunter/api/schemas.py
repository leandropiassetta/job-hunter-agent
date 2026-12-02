"""HTTP request and mutation response schemas."""

from __future__ import annotations

from uuid import UUID, uuid4

from pydantic import AnyHttpUrl, AwareDatetime, BaseModel, ConfigDict, Field

from job_hunter.api.settings import AuthenticationMode
from job_hunter.domain.catalog import SourcePostingContent
from job_hunter.domain.enums import (
    MatchRecommendation,
    OpportunityDecision,
    PriorityLevel,
)
from job_hunter.domain.profile import PreferenceContent, ResumeContent


class ApiModel(BaseModel):
    # Serialization schemas require every field (see DomainModel).
    model_config = ConfigDict(extra="forbid", json_schema_serialization_defaults_required=True)


class AuthenticationConfigurationResponse(ApiModel):
    mode: AuthenticationMode


class ProfileImportResponse(ApiModel):
    user_id: UUID
    resume_version: int = Field(ge=1)
    preference_version: int = Field(ge=1)
    resume_created: bool
    preference_created: bool


class DashboardProfileRequest(ApiModel):
    """Profile typed in the dashboard; ownership always comes from the principal."""

    display_name: str | None = Field(default=None, min_length=1, max_length=200)
    resume: ResumeContent
    preferences: PreferenceContent


class DashboardProfileResponse(ApiModel):
    user_id: UUID
    display_name: str
    resume_version: int = Field(ge=1)
    preference_version: int = Field(ge=1)
    resume: ResumeContent
    preferences: PreferenceContent


class DashboardJobRequest(ApiModel):
    """Job pasted in the dashboard; always imported into the private scope."""

    original_url: AnyHttpUrl | None = None
    job: SourcePostingContent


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

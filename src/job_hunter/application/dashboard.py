"""Read-model contracts for the local opportunity dashboard."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Protocol, Self
from uuid import UUID

from pydantic import AwareDatetime, ConfigDict, Field, model_validator

from job_hunter.config.models import BusinessRules
from job_hunter.domain.enums import (
    ConfidenceLevel,
    ContractType,
    JobAvailability,
    MatchAnalysisStatus,
    MatchRecommendation,
    OpportunityDecision,
    PriorityLevel,
    Seniority,
    WorkMode,
)
from job_hunter.domain.matching import MatchScoreReason
from job_hunter.domain.models import DomainModel, SalaryReference


class ImmutableReadModel(DomainModel):
    model_config = ConfigDict(frozen=True)


class DashboardFilters(ImmutableReadModel):
    search: str | None = Field(default=None, max_length=200)
    decision: OpportunityDecision | None = None
    availability: JobAvailability | None = None
    analysis_status: MatchAnalysisStatus | None = None
    recommendation: MatchRecommendation | None = None
    applied: bool | None = None


class DashboardSession(ImmutableReadModel):
    user_id: UUID
    display_name: str
    active_resume_version: int | None = None
    active_preference_version: int | None = None


class OpportunitySummary(ImmutableReadModel):
    opportunity_id: UUID
    scope_key: str
    source_posting_id: UUID
    source_id: str
    source_count: int = Field(ge=1)
    title: str
    company: str
    country_code: str | None = None
    city: str | None = None
    region: str | None = None
    work_mode: WorkMode
    contract_type: ContractType
    seniority: Seniority
    job_language: str | None = None
    availability: JobAvailability
    original_url: str | None = None
    source_published_at: AwareDatetime | None = None
    first_discovered_at: AwareDatetime
    last_observed_at: AwareDatetime
    overall_score: float | None = Field(default=None, ge=0, le=100)
    priority: PriorityLevel | None = None
    recommendation: MatchRecommendation | None = None
    analysis_status: MatchAnalysisStatus | None = None
    confidence: ConfidenceLevel | None = None
    evaluation_id: UUID | None = None
    evaluated_at: AwareDatetime | None = None
    human_review_required: bool
    decision: OpportunityDecision
    decision_revision: int = Field(ge=0)
    application_count: int = Field(ge=0)
    applied: bool

    @model_validator(mode="after")
    def applied_matches_receipts(self) -> Self:
        if self.applied != (self.application_count > 0):
            raise ValueError("applied must be derived from application receipts")
        return self


class ManualApplicationSummary(ImmutableReadModel):
    application_id: UUID
    source_posting_id: UUID
    source_id: str
    applied_at: AwareDatetime
    recorded_at: AwareDatetime
    note: str | None = None


class OpportunityDetail(ImmutableReadModel):
    opportunity: OpportunitySummary
    description: str
    requirements: tuple[str, ...] = ()
    salary_references: tuple[SalaryReference, ...] = ()
    evaluation_summary: str | None = None
    interview_potential_heuristic: float | None = Field(default=None, ge=0, le=100)
    score_reasons: tuple[MatchScoreReason, ...] = ()
    strengths: tuple[str, ...] = ()
    transferable_skills: tuple[str, ...] = ()
    gaps: tuple[str, ...] = ()
    risks: tuple[str, ...] = ()
    critical_questions: tuple[str, ...] = ()
    review_reasons: tuple[str, ...] = ()
    recommended_despite_stack_difference: bool = False
    applications: tuple[ManualApplicationSummary, ...] = ()


class OpportunityPage(ImmutableReadModel):
    items: tuple[OpportunitySummary, ...]
    next_cursor: str | None = None


class OpportunityCounts(ImmutableReadModel):
    """Counts over the same visible opportunities as the list (22C)."""

    total: int = Field(ge=0)
    open: int = Field(ge=0)
    recommended: int = Field(ge=0)
    saved: int = Field(ge=0)
    interested: int = Field(ge=0)
    applied: int = Field(ge=0)
    new_since: int | None = Field(default=None, ge=0)


class EvaluationCounts(ImmutableReadModel):
    """The user's match state per visible opportunity; no match is `not_evaluated`."""

    completed: int = Field(ge=0)
    pending: int = Field(ge=0)
    stale: int = Field(ge=0)
    failed: int = Field(ge=0)
    archived: int = Field(ge=0)
    not_evaluated: int = Field(ge=0)


class DashboardOverview(ImmutableReadModel):
    generated_at: AwareDatetime
    opportunities: OpportunityCounts
    evaluations: EvaluationCounts


class SourceErrorCategory(StrEnum):
    """Public category of a source's last error; the internal code never leaves."""

    NETWORK = "network"
    HTTP_STATUS = "http_status"
    ACCESS_REJECTED = "access_rejected"
    INVALID_RESPONSE = "invalid_response"
    CONFIGURATION = "configuration"
    INTERNAL = "internal"
    UNKNOWN = "unknown"


_SOURCE_ERROR_CATEGORIES: dict[str, SourceErrorCategory] = {
    "network_error": SourceErrorCategory.NETWORK,
    "collection_deadline_exceeded": SourceErrorCategory.NETWORK,
    "http_status": SourceErrorCategory.HTTP_STATUS,
    "redirect_rejected": SourceErrorCategory.ACCESS_REJECTED,
    "unexpected_host": SourceErrorCategory.ACCESS_REJECTED,
    "source_not_approved": SourceErrorCategory.ACCESS_REJECTED,
    "invalid_json": SourceErrorCategory.INVALID_RESPONSE,
    "invalid_envelope": SourceErrorCategory.INVALID_RESPONSE,
    "invalid_content_length": SourceErrorCategory.INVALID_RESPONSE,
    "unexpected_content_type": SourceErrorCategory.INVALID_RESPONSE,
    "response_too_large": SourceErrorCategory.INVALID_RESPONSE,
    "job_limit_exceeded": SourceErrorCategory.INVALID_RESPONSE,
    "invalid_source_record": SourceErrorCategory.INVALID_RESPONSE,
    "partial_source_records": SourceErrorCategory.INVALID_RESPONSE,
    "unstable_pagination": SourceErrorCategory.INVALID_RESPONSE,
    "invalid_source_config": SourceErrorCategory.CONFIGURATION,
    "source_config_mismatch": SourceErrorCategory.CONFIGURATION,
    "duplicate_source_id": SourceErrorCategory.CONFIGURATION,
    "curated_sources_invalid": SourceErrorCategory.CONFIGURATION,
    "worker_internal_error": SourceErrorCategory.INTERNAL,
    "lease_expired": SourceErrorCategory.INTERNAL,
    "retryable_import_failure": SourceErrorCategory.INTERNAL,
    "catalog_absence_failed": SourceErrorCategory.INTERNAL,
}


def source_error_category(code: str | None) -> SourceErrorCategory | None:
    """Total mapping: any other persisted code is `unknown`, never echoed."""
    if code is None:
        return None
    return _SOURCE_ERROR_CATEGORIES.get(code, SourceErrorCategory.UNKNOWN)


class SourceStatus(ImmutableReadModel):
    """Registered collection state of one source (not a list of enabled sources)."""

    source_id: str
    last_attempt_at: AwareDatetime | None = None
    last_remote_success_at: AwareDatetime | None = None
    last_data_change_at: AwareDatetime | None = None
    next_allowed_at: AwareDatetime | None = None
    consecutive_failures: int = Field(ge=0)
    last_error_category: SourceErrorCategory | None = None


class SourceStatusList(ImmutableReadModel):
    items: tuple[SourceStatus, ...]


class LocationGroupOption(ImmutableReadModel):
    id: str
    label: str
    country_code: str
    state_code: str


class LocationGroupCatalog(ImmutableReadModel):
    policy_id: str
    revision: int = Field(ge=1)
    items: tuple[LocationGroupOption, ...]


def location_group_catalog(rules: BusinessRules) -> LocationGroupCatalog:
    """The policy's location groups by name, in policy order, without cities or priorities."""
    return LocationGroupCatalog(
        policy_id=rules.policy_id,
        revision=rules.revision,
        items=tuple(
            LocationGroupOption(
                id=group.id,
                label=group.label,
                country_code=group.country_code,
                state_code=group.state_code,
            )
            for group in rules.location_groups
        ),
    )


class DashboardQueryRepository(Protocol):
    def get_session(self, user_id: UUID) -> DashboardSession | None: ...

    def list_opportunities(
        self,
        user_id: UUID,
        *,
        filters: DashboardFilters,
        cursor: str | None,
        limit: int,
    ) -> OpportunityPage: ...

    def get_opportunity(
        self,
        user_id: UUID,
        opportunity_id: UUID,
    ) -> OpportunityDetail | None: ...

    def get_overview(
        self,
        user_id: UUID,
        *,
        new_since: datetime | None,
    ) -> tuple[OpportunityCounts, EvaluationCounts]: ...

    def list_source_states(self) -> tuple[SourceStatus, ...]: ...


class DashboardQueryService:
    def __init__(self, repository: DashboardQueryRepository) -> None:
        self._repository = repository

    def get_session(self, user_id: UUID) -> DashboardSession | None:
        return self._repository.get_session(user_id)

    def list_opportunities(
        self,
        user_id: UUID,
        *,
        filters: DashboardFilters | None = None,
        cursor: str | None = None,
        limit: int = 25,
    ) -> OpportunityPage:
        if not 1 <= limit <= 100:
            raise ValueError("dashboard page size must be between 1 and 100")
        return self._repository.list_opportunities(
            user_id,
            filters=filters or DashboardFilters(),
            cursor=cursor,
            limit=limit,
        )

    def get_opportunity(
        self,
        user_id: UUID,
        opportunity_id: UUID,
    ) -> OpportunityDetail | None:
        return self._repository.get_opportunity(user_id, opportunity_id)

    def get_overview(
        self,
        user_id: UUID,
        *,
        generated_at: datetime,
        new_since: datetime | None = None,
    ) -> DashboardOverview:
        opportunities, evaluations = self._repository.get_overview(user_id, new_since=new_since)
        return DashboardOverview(
            generated_at=generated_at,
            opportunities=opportunities,
            evaluations=evaluations,
        )

    def list_source_states(self) -> SourceStatusList:
        return SourceStatusList(items=self._repository.list_source_states())

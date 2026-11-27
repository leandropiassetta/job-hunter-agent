"""Read-model contracts for the local opportunity dashboard."""

from __future__ import annotations

from typing import Protocol, Self
from uuid import UUID

from pydantic import AwareDatetime, ConfigDict, Field, model_validator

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

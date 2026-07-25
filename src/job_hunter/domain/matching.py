"""Per-user matching models separated from the shared job catalog."""

from __future__ import annotations

from uuid import UUID, uuid4

from pydantic import AwareDatetime, ConfigDict, Field, field_validator, model_validator

from job_hunter.domain.enums import (
    ConfidenceLevel,
    MatchAnalysisStatus,
    MatchRecommendation,
    PriorityLevel,
)
from job_hunter.domain.models import DomainModel, NonEmptyString


class ImmutableMatchRecord(DomainModel):
    model_config = ConfigDict(frozen=True)


def _normalized_items(values: tuple[str, ...]) -> tuple[str, ...]:
    result: list[str] = []
    seen: set[str] = set()
    for raw_value in values:
        value = raw_value.strip()
        folded = value.casefold()
        if value and folded not in seen:
            seen.add(folded)
            result.append(value)
    return tuple(result)


class MatchEvaluation(ImmutableMatchRecord):
    """Immutable evaluation produced from explicit input and rule versions."""

    evaluation_id: UUID = Field(default_factory=uuid4)
    match_id: UUID
    user_id: UUID
    opportunity_id: UUID
    candidate_profile_id: NonEmptyString
    candidate_profile_version: int = Field(ge=1)
    job_projection_version: int = Field(ge=1)
    rules_policy_id: NonEmptyString
    rules_revision: int = Field(ge=1)
    model_version: str | None = None
    prompt_version: str | None = None
    input_hash: NonEmptyString
    evaluated_at: AwareDatetime
    overall_score: float = Field(ge=0, le=100)
    direct_fit_score: float = Field(ge=0, le=100)
    transferability_score: float = Field(ge=0, le=100)
    priority: PriorityLevel
    recommendation: MatchRecommendation
    explanation: NonEmptyString
    strengths: tuple[str, ...] = ()
    gaps: tuple[str, ...] = ()
    risks: tuple[str, ...] = ()
    critical_questions: tuple[str, ...] = ()
    confidence: ConfidenceLevel = ConfidenceLevel.UNKNOWN
    human_review_required: bool = False

    @field_validator("strengths", "gaps", "risks", "critical_questions")
    @classmethod
    def normalize_explanation_items(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        return _normalized_items(values)

    @model_validator(mode="after")
    def evaluation_has_a_result(self) -> MatchEvaluation:
        if self.recommendation == MatchRecommendation.UNASSESSED:
            raise ValueError("a completed evaluation cannot be unassessed")
        if self.model_version is None and self.prompt_version is not None:
            raise ValueError("prompt version requires a model version")
        return self


class UserJobMatch(DomainModel):
    """Tenant-owned relationship between a user and a shared opportunity."""

    match_id: UUID = Field(default_factory=uuid4)
    user_id: UUID
    opportunity_id: UUID
    analysis_status: MatchAnalysisStatus = MatchAnalysisStatus.PENDING
    recommendation: MatchRecommendation = MatchRecommendation.UNASSESSED
    current_evaluation_id: UUID | None = None
    evaluation_ids: tuple[UUID, ...] = ()
    created_at: AwareDatetime
    updated_at: AwareDatetime

    @field_validator("evaluation_ids")
    @classmethod
    def unique_evaluation_ids(cls, values: tuple[UUID, ...]) -> tuple[UUID, ...]:
        if len(values) != len(set(values)):
            raise ValueError("evaluation identifiers must be unique")
        return values

    @model_validator(mode="after")
    def valid_current_evaluation(self) -> UserJobMatch:
        if self.updated_at < self.created_at:
            raise ValueError("match update cannot precede creation")
        if self.current_evaluation_id is not None:
            if self.current_evaluation_id not in self.evaluation_ids:
                raise ValueError("current evaluation must belong to the match")
        elif self.recommendation != MatchRecommendation.UNASSESSED:
            raise ValueError("a recommendation requires a current evaluation")
        if self.analysis_status == MatchAnalysisStatus.COMPLETED:
            if self.current_evaluation_id is None:
                raise ValueError("completed matching requires a current evaluation")
            if self.recommendation == MatchRecommendation.UNASSESSED:
                raise ValueError("completed matching requires a recommendation")
        return self

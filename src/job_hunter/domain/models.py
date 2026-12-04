"""Validated domain data used by collection, consolidation, scoring, and reports."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID, uuid4

from pydantic import (
    AnyHttpUrl,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from job_hunter.domain.enums import (
    ConfidenceLevel,
    ContractType,
    EvidenceType,
    JobStatus,
    PriorityLevel,
    Recommendation,
    RuleCategory,
    SalaryPeriod,
    SalaryReferenceType,
    Seniority,
    ValueBasis,
    WorkMode,
)

NonEmptyString = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
CountryCode = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=2)]
EvidenceValue = str | int | float | bool | list[str] | None


def utc_now() -> datetime:
    return datetime.now(UTC)


class DomainModel(BaseModel):
    # Serialization schemas require every field: responses always serialize all
    # fields, so the generated API contracts reject a missing one.
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_assignment=True,
        json_schema_serialization_defaults_required=True,
    )


class Location(DomainModel):
    country_code: CountryCode | None = None
    state_code: str | None = None
    city: NonEmptyString | None = None
    region: str | None = None

    @field_validator("country_code", "state_code")
    @classmethod
    def uppercase_codes(cls, value: str | None) -> str | None:
        return value.upper() if value is not None else None


class TechnologyPreference(DomainModel):
    technology: NonEmptyString
    priority: PriorityLevel = PriorityLevel.MEDIUM


class CandidatePreferences(DomainModel):
    remote_brazil: bool = True
    hybrid_enabled: bool = True
    onsite_enabled: bool = True
    accepted_seniorities: list[Seniority] = Field(default_factory=list)
    accepted_contract_types: list[ContractType] = Field(default_factory=list)
    technology_targets: list[TechnologyPreference] = Field(default_factory=list)
    accepted_location_group_ids: list[str] = Field(default_factory=list)
    other_locations_require_review: bool = True
    preferred_job_languages: list[str] = Field(default_factory=lambda: ["pt-BR"])
    other_job_languages_auto_exclude: bool = False

    @field_validator("technology_targets", mode="before")
    @classmethod
    def normalize_legacy_technology_targets(cls, value: object) -> object:
        if isinstance(value, (list, tuple)):
            return [{"technology": item} if isinstance(item, str) else item for item in value]
        return value


class SkillEvidence(DomainModel):
    skill: NonEmptyString
    evidence_type: EvidenceType
    professionally_validated: bool = False
    years_of_experience: float | None = Field(default=None, ge=0)


class RolePreference(DomainModel):
    role: NonEmptyString
    priority: PriorityLevel = PriorityLevel.MEDIUM


class SalaryRange(DomainModel):
    currency: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=3)]
    period: SalaryPeriod
    minimum: Decimal = Field(gt=0)
    maximum: Decimal = Field(gt=0)
    contract_type: ContractType = ContractType.UNKNOWN
    value_basis: ValueBasis = ValueBasis.UNKNOWN

    @field_validator("currency")
    @classmethod
    def uppercase_currency(cls, value: str) -> str:
        return value.upper()

    @model_validator(mode="after")
    def maximum_not_below_minimum(self) -> SalaryRange:
        if self.maximum < self.minimum:
            raise ValueError("salary maximum must be greater than or equal to minimum")
        return self


class SalaryExpectation(DomainModel):
    configured: bool = False
    ranges: list[SalaryRange] = Field(default_factory=list)

    @model_validator(mode="after")
    def configured_expectation_has_ranges(self) -> SalaryExpectation:
        if self.configured and not self.ranges:
            raise ValueError("configured salary expectation requires at least one range")
        return self


class SalaryReference(DomainModel):
    reference_type: SalaryReferenceType
    salary_range: SalaryRange
    source_id: str | None = None
    source_url: AnyHttpUrl | None = None
    observed_at: AwareDatetime | None = None
    role: str | None = None
    company: str | None = None
    location: str | None = None
    seniority: Seniority = Seniority.UNKNOWN
    disclaimer: str | None = None


class CandidateProfileVersion(DomainModel):
    schema_version: int = Field(ge=1)
    profile_id: NonEmptyString
    profile_version: int = Field(ge=1)
    data_classification: NonEmptyString
    display_name: NonEmptyString
    location: Location
    preferences: CandidatePreferences
    evidence_text: str | None = None
    language_proficiency: dict[str, str] = Field(default_factory=dict)
    salary_expectation: SalaryExpectation = Field(default_factory=SalaryExpectation)
    skill_evidence: list[SkillEvidence] = Field(default_factory=list)
    role_preference: list[RolePreference] = Field(default_factory=list)

    def validated_skill_names(self, *, professional_only: bool = False) -> set[str]:
        skills: set[str] = set()
        for evidence in self.skill_evidence:
            if professional_only and not evidence.professionally_validated:
                continue
            skills.add(evidence.skill.casefold())
        return skills


class ConfidenceAssessment(DomainModel):
    level: ConfidenceLevel
    reasons: list[NonEmptyString] = Field(min_length=1)
    rule_id: NonEmptyString
    rule_revision: int = Field(ge=1)
    assessed_at: AwareDatetime = Field(default_factory=utc_now)


class SourceObservation(DomainModel):
    observation_id: UUID = Field(default_factory=uuid4)
    job_group_key: NonEmptyString
    source_id: NonEmptyString
    source_name: NonEmptyString
    original_id: str | None = None
    original_url: AnyHttpUrl | None = None
    source_published_at: AwareDatetime | None = None
    observed_at: AwareDatetime
    last_verified_at: AwareDatetime
    connector_version: NonEmptyString = "mock-1.0"
    schema_version: NonEmptyString = "1.0"
    title: NonEmptyString
    company: NonEmptyString
    location: Location
    work_mode: WorkMode = WorkMode.UNKNOWN
    contract_type: ContractType = ContractType.UNKNOWN
    seniority: Seniority = Seniority.UNKNOWN
    description: NonEmptyString
    requirements: list[str] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)
    primary_technology: str | None = None
    job_language: str | None = None
    is_open: bool | None = None
    relocation_required: bool | None = None
    salary_references: list[SalaryReference] = Field(default_factory=list)
    source_confidence: ConfidenceLevel = ConfidenceLevel.MEDIUM

    @field_validator("requirements", "technologies")
    @classmethod
    def unique_nonempty_values(cls, values: list[str]) -> list[str]:
        result: list[str] = []
        seen: set[str] = set()
        for raw_value in values:
            value = raw_value.strip()
            folded = value.casefold()
            if value and folded not in seen:
                seen.add(folded)
                result.append(value)
        return result

    @model_validator(mode="after")
    def verification_not_before_observation(self) -> SourceObservation:
        if self.last_verified_at < self.observed_at:
            raise ValueError("last_verified_at cannot be before observed_at")
        return self


class EvidenceClaim(DomainModel):
    claim_id: UUID = Field(default_factory=uuid4)
    observation_id: UUID
    source_id: NonEmptyString
    field_name: NonEmptyString
    original_value: EvidenceValue
    normalized_value: EvidenceValue
    confidence: ConfidenceAssessment


class ConsolidatedFact(DomainModel):
    field_name: NonEmptyString
    value: EvidenceValue
    supporting_claim_ids: list[UUID] = Field(min_length=1)
    conflicting_claim_ids: list[UUID] = Field(default_factory=list)
    confidence: ConfidenceAssessment
    resolution_rule_id: NonEmptyString
    resolution_rule_revision: int = Field(ge=1)
    consolidated_at: AwareDatetime = Field(default_factory=utc_now)


class ScoreReason(DomainModel):
    rule_id: NonEmptyString
    category: RuleCategory
    impact: float
    explanation: NonEmptyString
    evidence: list[str] = Field(default_factory=list)


class ScoreEvaluation(DomainModel):
    rules_policy_id: NonEmptyString
    rules_revision: int = Field(ge=1)
    evaluated_at: AwareDatetime
    direct_fit_score: float = Field(ge=0, le=100)
    transferability_score: float = Field(ge=0, le=100)
    location_score: float = Field(ge=0, le=100)
    freshness_score: float = Field(ge=0, le=100)
    priority_score: float = Field(ge=0, le=100)
    interview_potential_heuristic: float | None = Field(ge=0, le=100)
    reasons: list[ScoreReason] = Field(min_length=1)
    direct_matches: list[str] = Field(default_factory=list)
    transferable_skills: list[str] = Field(default_factory=list)
    technical_gaps: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    recommendation: Recommendation
    active_for_application: bool = True
    human_review_required: bool = False
    review_reasons: list[str] = Field(default_factory=list)
    recommended_despite_stack_difference: bool = False


class JobPosting(DomainModel):
    job_id: UUID = Field(default_factory=uuid4)
    group_key: NonEmptyString
    observations: list[SourceObservation] = Field(min_length=1)
    evidence_claims: list[EvidenceClaim] = Field(default_factory=list)
    consolidated_facts: dict[str, ConsolidatedFact] = Field(default_factory=dict)
    title: NonEmptyString
    company: NonEmptyString
    location: Location
    work_mode: WorkMode
    contract_type: ContractType
    seniority: Seniority
    description: NonEmptyString
    requirements: list[str] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)
    primary_technology: str | None = None
    job_language: str | None = None
    is_open: bool | None = None
    relocation_required: bool | None = None
    salary_references: list[SalaryReference] = Field(default_factory=list)
    published_at: AwareDatetime | None = None
    first_collected_at: AwareDatetime
    last_verified_at: AwareDatetime
    status: JobStatus = JobStatus.NEW
    possible_duplicate: bool = False
    human_review_required: bool = False
    # Structured fields whose sources report divergent known values (ADR-0026).
    consolidation_conflicts: list[NonEmptyString] = Field(default_factory=list)
    score: ScoreEvaluation | None = None

    @model_validator(mode="after")
    def observations_match_group_and_time(self) -> JobPosting:
        if any(item.job_group_key != self.group_key for item in self.observations):
            raise ValueError("all observations must match the job group key")
        if self.last_verified_at < self.first_collected_at:
            raise ValueError("last_verified_at cannot be before first_collected_at")
        return self


class CollectorError(DomainModel):
    code: NonEmptyString
    message: NonEmptyString
    record_id: str | None = None


class SearchQuery(DomainModel):
    keywords: list[str] = Field(default_factory=list)
    country_code: CountryCode = "BR"
    include_remote: bool = True


class CollectionBatch(DomainModel):
    source_id: NonEmptyString
    collected_at: AwareDatetime
    observations: list[SourceObservation] = Field(default_factory=list)
    errors: list[CollectorError] = Field(default_factory=list)
    served_from_cache: bool = False
    cursor: str | None = None


class ReportMetadata(DomainModel):
    generated_at: AwareDatetime
    candidate_profile_id: NonEmptyString
    candidate_profile_version: int = Field(ge=1)
    rules_policy_id: NonEmptyString
    rules_revision: int = Field(ge=1)
    reference_date: date

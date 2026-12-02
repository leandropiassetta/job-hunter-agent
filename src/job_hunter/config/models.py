"""Typed schemas for configurable deterministic business rules."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from job_hunter.domain.enums import PriorityLevel


class ConfigModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, validate_assignment=True)


class EligibilityRules(ConfigModel):
    different_primary_stack_auto_exclude: bool
    different_job_language_auto_exclude: bool
    missing_salary_auto_exclude: bool
    salary_outside_expectation_auto_exclude: bool
    old_but_open_job_auto_exclude: bool
    closed_job_active_queue: bool
    closed_job_preserve_history: bool


class ExplainabilityRules(ConfigModel):
    record_rule_id: bool
    record_rule_revision: bool
    record_evidence: bool
    record_score_impact: bool
    record_direct_matches: bool
    record_transferable_skills: bool
    record_technical_gaps: bool
    record_risks: bool
    record_recommendation: bool
    record_human_review_reasons: bool


class WorkModeRules(ConfigModel):
    remote_brazil_enabled: bool
    remote_brazil_priority: PriorityLevel
    hybrid_in_accepted_groups_enabled: bool
    onsite_in_accepted_groups_enabled: bool
    other_locations_keep_eligible: bool
    other_locations_require_review: bool
    disabled_work_mode_location_score: float = Field(default=30, ge=0, le=100)
    # ADR-0026: a job in a work mode the candidate disabled stays analyzed and
    # listed, but asks for human review.
    disabled_work_mode_requires_review: bool = True


class LocationCityRule(ConfigModel):
    canonical_name: str = Field(min_length=1)
    aliases: list[str] = Field(min_length=1)


class LocationGroupRule(ConfigModel):
    id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    country_code: str = Field(min_length=2, max_length=2)
    state_code: str = Field(min_length=2, max_length=2)
    priority: PriorityLevel
    cities: list[LocationCityRule] = Field(min_length=1)


class JobLanguageRules(ConfigModel):
    preferred: list[str] = Field(min_length=1)
    preferred_priority_bonus: float
    other_language_priority_bonus: float
    unknown_language_priority_bonus: float
    other_language_auto_exclude: bool


class FreshnessBand(ConfigModel):
    id: str = Field(min_length=1)
    minimum_days: int = Field(ge=0)
    maximum_days: int | None = Field(default=None, ge=0)
    priority: PriorityLevel
    score_adjustment: float = Field(ge=0)

    @model_validator(mode="after")
    def valid_range(self) -> FreshnessBand:
        if self.maximum_days is not None and self.maximum_days < self.minimum_days:
            raise ValueError("freshness maximum_days cannot be below minimum_days")
        return self


class FreshnessUnknownRule(ConfigModel):
    score: float = Field(default=50, ge=0, le=100)
    requires_review: bool = True


class DimensionWeights(ConfigModel):
    direct_fit: float = Field(ge=0)
    transferability: float = Field(ge=0)
    location_and_work_mode: float = Field(ge=0)
    freshness: float = Field(ge=0)

    @model_validator(mode="after")
    def sum_to_one_hundred(self) -> DimensionWeights:
        total = (
            self.direct_fit + self.transferability + self.location_and_work_mode + self.freshness
        )
        if abs(total - 100) > 0.001:
            raise ValueError("scoring dimension weights must sum to 100")
        return self


class ScoreThresholds(ConfigModel):
    high_priority: float = Field(ge=0, le=100)
    apply: float = Field(ge=0, le=100)
    review: float = Field(ge=0, le=100)

    @model_validator(mode="after")
    def descending_thresholds(self) -> ScoreThresholds:
        if not self.high_priority > self.apply > self.review:
            raise ValueError("score thresholds must descend from high_priority to review")
        return self


class TechnologyScoring(ConfigModel):
    direct_match_base_points: float = Field(ge=0)
    additional_match_points: float = Field(ge=0)
    maximum_direct_technology_points: float = Field(ge=0, le=100)
    different_stack_transferability_base: float = Field(ge=0, le=100)
    # ADR-0026: matches backed only by non-professional evidence (project,
    # education, study or unvalidated statements) add to transferability.
    non_professional_match_points: float = Field(default=5, ge=0, le=100)
    maximum_non_professional_points: float = Field(default=15, ge=0, le=100)
    aliases: dict[str, list[str]] = Field(min_length=1)
    case_sensitive_aliases: dict[str, list[str]] = Field(default_factory=dict)

    @model_validator(mode="after")
    def case_sensitive_aliases_reference_aliases(self) -> TechnologyScoring:
        unknown = sorted(set(self.case_sensitive_aliases) - set(self.aliases))
        if unknown:
            raise ValueError(
                "case_sensitive_aliases must reference configured technologies: "
                + ", ".join(unknown)
            )
        return self


class SignalRule(ConfigModel):
    id: str = Field(min_length=1)
    terms: list[str] = Field(min_length=1)
    points: float = Field(gt=0)
    case_sensitive_terms: list[str] = Field(default_factory=list)
    excluded_terms: list[str] = Field(default_factory=list)
    title_only: bool = False


class StackRules(ConfigModel):
    proven_primary_stack_adjustment: float
    transferable_backend_stack_adjustment: float
    unproven_primary_language_adjustment: float
    unproven_primary_language_auto_exclude: bool


class RiskRules(ConfigModel):
    missing_required_engineering_fundamentals_adjustment: float
    mandatory_relocation_adjustment: float
    unknown_mandatory_english_adjustment: float
    unknown_mandatory_english_requires_review: bool
    mandatory_english_terms: list[str] = Field(
        default_factory=lambda: [
            "advanced english",
            "fluent english",
            "ingles avancado",
            "ingles fluente",
        ],
        min_length=1,
    )
    # ADR-0026: phrases that state the obligation themselves; a clause with a
    # negation word never counts, so doubt stays unknown instead of negative.
    mandatory_relocation_terms: list[str] = Field(
        default_factory=lambda: [
            "relocation required",
            "relocation is required",
            "relocation is mandatory",
            "mandatory relocation",
            "must relocate",
            "realocacao obrigatoria",
            "mudanca obrigatoria",
        ],
    )
    relocation_negation_terms: list[str] = Field(
        default_factory=lambda: ["no", "not", "nao", "sem", "without"],
    )


class PreferenceScoring(ConfigModel):
    role_target_bonus: float = Field(default=0, ge=0, le=20)
    technology_target_bonus: float = Field(default=0, ge=0, le=20)
    technology_target_max_bonus: float = Field(default=0, ge=0, le=40)
    target_priority_factors: dict[PriorityLevel, Annotated[float, Field(ge=0, le=2)]] = Field(
        default_factory=dict
    )
    seniority_outside_accepted_adjustment: float = Field(default=0, ge=-40, le=0)
    contract_outside_accepted_adjustment: float = Field(default=0, ge=-40, le=0)
    salary_below_expectation_adjustment: float = Field(default=0, ge=-40, le=0)


class ScoringRules(ConfigModel):
    minimum_score: float = Field(ge=0, le=100)
    maximum_score: float = Field(ge=0, le=100)
    record_all_applied_rules: bool
    case_sensitive_exclusions: list[str] = Field(default_factory=list)
    label_interview_indicator_as_heuristic: bool
    unknown_data_requires_negative_score: bool
    dimension_weights: DimensionWeights
    thresholds: ScoreThresholds
    technology: TechnologyScoring
    role_signals: list[SignalRule] = Field(min_length=1)
    fundamental_signals: list[SignalRule] = Field(min_length=1)
    stack_rules: StackRules
    risk_rules: RiskRules
    preferences: PreferenceScoring = Field(default_factory=PreferenceScoring)

    @model_validator(mode="after")
    def valid_bounds_and_unique_signals(self) -> ScoringRules:
        if self.maximum_score <= self.minimum_score:
            raise ValueError("maximum_score must be greater than minimum_score")
        signal_ids = [item.id for item in self.role_signals + self.fundamental_signals]
        if len(signal_ids) != len(set(signal_ids)):
            raise ValueError("scoring signal ids must be unique")
        return self


class MarketSalarySource(ConfigModel):
    id: str = Field(min_length=1)
    enabled: bool
    access_mode: str = Field(min_length=1)
    require_source_url: bool
    require_observed_at: bool
    never_present_as_job_offer: bool


class SalaryRules(ConfigModel):
    candidate_expectation_type: str
    market_estimate_type: str
    job_advertised_type: str
    keep_references_independent: bool
    use_salary_as_automatic_exclusion: bool
    critical_form_answer_requires_equivalent_approved_rule: bool
    market_sources: list[MarketSalarySource] = Field(default_factory=list)


class BusinessRules(ConfigModel):
    schema_version: int = Field(ge=1)
    policy_id: str = Field(min_length=1)
    revision: int = Field(ge=1)
    effective_from: date
    eligibility: EligibilityRules
    explainability: ExplainabilityRules
    work_modes: WorkModeRules
    location_groups: list[LocationGroupRule] = Field(min_length=1)
    job_language: JobLanguageRules
    freshness_bands: list[FreshnessBand] = Field(min_length=1)
    freshness_unknown: FreshnessUnknownRule = Field(default_factory=FreshnessUnknownRule)
    scoring: ScoringRules
    salary: SalaryRules

    @model_validator(mode="after")
    def validate_collections(self) -> BusinessRules:
        location_ids = [item.id for item in self.location_groups]
        if len(location_ids) != len(set(location_ids)):
            raise ValueError("location group ids must be unique")

        bands = sorted(self.freshness_bands, key=lambda item: item.minimum_days)
        if bands[0].minimum_days != 0:
            raise ValueError("freshness bands must begin at day zero")
        for previous, current in zip(bands, bands[1:], strict=False):
            if previous.maximum_days is None:
                raise ValueError("only the last freshness band may omit maximum_days")
            if current.minimum_days != previous.maximum_days + 1:
                raise ValueError("freshness bands must be contiguous and non-overlapping")
        if bands[-1].maximum_days is not None:
            raise ValueError("last freshness band must be open ended")
        return self

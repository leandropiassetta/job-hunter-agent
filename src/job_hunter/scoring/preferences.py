"""Non-eliminatory adjustments based on explicit candidate preferences."""

from dataclasses import dataclass
from decimal import Decimal

from job_hunter.config.models import BusinessRules
from job_hunter.domain.enums import (
    ContractType,
    PriorityLevel,
    RuleCategory,
    SalaryPeriod,
    SalaryReferenceType,
    Seniority,
    ValueBasis,
)
from job_hunter.domain.models import CandidateProfileVersion, JobPosting, SalaryRange, ScoreReason
from job_hunter.scoring.normalization import canonical_technology
from job_hunter.scoring.signals import role_target_matches

_COMPARABLE_CONTRACT_TYPES = (
    frozenset({ContractType.CLT, ContractType.PJ}),
    frozenset({ContractType.FULL_TIME, ContractType.PART_TIME}),
)


@dataclass(frozen=True, slots=True)
class PreferenceAssessment:
    adjustment: float
    reasons: tuple[ScoreReason, ...]
    risks: tuple[str, ...]


def assess_preferences(
    job: JobPosting,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    *,
    job_technologies: frozenset[str],
) -> PreferenceAssessment:
    config = rules.scoring.preferences
    reasons: list[ScoreReason] = []
    risks: list[str] = []

    def factor(priority: PriorityLevel) -> float:
        return config.target_priority_factors.get(priority, 1.0)

    matched_role = max(
        (item for item in candidate.role_preference if role_target_matches(job.title, item.role)),
        key=lambda item: factor(item.priority),
        default=None,
    )
    if matched_role is not None and (
        role_impact := config.role_target_bonus * factor(matched_role.priority)
    ):
        reasons.append(
            ScoreReason(
                rule_id="preference.role-target",
                category=RuleCategory.PREFERENCE,
                impact=role_impact,
                explanation="The job title matches a role target chosen by the candidate.",
                evidence=[matched_role.role, matched_role.priority.value],
            )
        )

    technology = rules.scoring.technology
    matched_technologies: dict[str, float] = {}
    for target in candidate.preferences.technology_targets:
        name = canonical_technology(
            target.technology, technology.aliases, technology.case_sensitive_aliases
        )
        if name in job_technologies:
            matched_technologies[name] = max(
                matched_technologies.get(name, 0.0), factor(target.priority)
            )
    technology_impact = min(
        sum(matched_technologies.values()) * config.technology_target_bonus,
        config.technology_target_max_bonus,
    )
    if technology_impact != 0:
        reasons.append(
            ScoreReason(
                rule_id="preference.technology-target",
                category=RuleCategory.PREFERENCE,
                impact=technology_impact,
                explanation="The job mentions technologies the candidate wants to work with.",
                evidence=sorted(matched_technologies),
            )
        )

    accepted = candidate.preferences.accepted_seniorities
    if (
        accepted
        and job.seniority is not Seniority.UNKNOWN
        and job.seniority not in accepted
        and config.seniority_outside_accepted_adjustment != 0
    ):
        reasons.append(
            ScoreReason(
                rule_id="preference.seniority-outside-accepted",
                category=RuleCategory.PREFERENCE,
                impact=config.seniority_outside_accepted_adjustment,
                explanation=(
                    "The job seniority is outside the seniorities accepted by the "
                    "candidate; the job remains eligible."
                ),
                evidence=[job.seniority.value],
            )
        )
        risks.append(f"Job seniority '{job.seniority.value}' is outside the accepted seniorities.")

    comparable_contracts = next(
        (group for group in _COMPARABLE_CONTRACT_TYPES if job.contract_type in group), frozenset()
    )
    accepted_contracts = comparable_contracts.intersection(
        candidate.preferences.accepted_contract_types
    )
    if (
        accepted_contracts
        and job.contract_type not in accepted_contracts
        and config.contract_outside_accepted_adjustment != 0
    ):
        message = f"Job contract '{job.contract_type.value}' is outside the accepted types."
        reasons.append(
            ScoreReason(
                rule_id="preference.contract-outside-accepted",
                category=RuleCategory.PREFERENCE,
                impact=config.contract_outside_accepted_adjustment,
                explanation=message,
                evidence=[job.contract_type.value, *sorted(accepted_contracts)],
            )
        )
        risks.append(message)

    if config.salary_below_expectation_adjustment != 0:
        salary_evidence = _below_expected_salary(job, candidate)
        if salary_evidence:
            message = "Comparable advertised salary is below the candidate's minimum."
            reasons.append(
                ScoreReason(
                    rule_id="preference.advertised-salary-below-minimum",
                    category=RuleCategory.PREFERENCE,
                    impact=config.salary_below_expectation_adjustment,
                    explanation=message,
                    evidence=salary_evidence,
                )
            )
            risks.append(message)

    return PreferenceAssessment(
        adjustment=sum(reason.impact for reason in reasons),
        reasons=tuple(reasons),
        risks=tuple(risks),
    )


def _salary_context(salary: SalaryRange) -> tuple[str, SalaryPeriod, ContractType, ValueBasis]:
    return salary.currency, salary.period, salary.contract_type, salary.value_basis


def _below_expected_salary(job: JobPosting, candidate: CandidateProfileVersion) -> list[str]:
    expectation = candidate.salary_expectation
    if not expectation.configured:
        return []
    minimum_by_context: dict[tuple[str, SalaryPeriod, ContractType, ValueBasis], Decimal] = {}
    for salary in expectation.ranges:
        if (
            salary.period is not SalaryPeriod.UNKNOWN
            and salary.contract_type is not ContractType.UNKNOWN
            and salary.value_basis is not ValueBasis.UNKNOWN
        ):
            context = _salary_context(salary)
            minimum_by_context[context] = min(
                minimum_by_context.get(context, salary.minimum), salary.minimum
            )

    evidence: list[str] = []
    for reference in job.salary_references:
        if reference.reference_type is not SalaryReferenceType.JOB_ADVERTISED:
            continue
        salary = reference.salary_range
        context = _salary_context(salary)
        minimum = minimum_by_context.get(context)
        if minimum is None or salary.maximum >= minimum:
            return []
        evidence.append(f"{'/'.join(context)}: {salary.maximum} < {minimum}")
    return evidence

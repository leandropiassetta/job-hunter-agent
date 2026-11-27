"""Non-eliminatory adjustments from the candidate's role, technology and seniority choices."""

from dataclasses import dataclass

from job_hunter.config.models import BusinessRules
from job_hunter.domain.enums import RuleCategory, Seniority
from job_hunter.domain.models import CandidateProfileVersion, JobPosting, ScoreReason
from job_hunter.scoring.normalization import canonical_technology
from job_hunter.scoring.signals import role_target_matches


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

    matched_role = next(
        (
            item.role
            for item in candidate.role_preference
            if role_target_matches(job.title, item.role)
        ),
        None,
    )
    if matched_role is not None and config.role_target_bonus != 0:
        reasons.append(
            ScoreReason(
                rule_id="preference.role-target",
                category=RuleCategory.PREFERENCE,
                impact=config.role_target_bonus,
                explanation="The job title matches a role target chosen by the candidate.",
                evidence=[matched_role],
            )
        )

    technology = rules.scoring.technology
    targets = {
        canonical_technology(item, technology.aliases, technology.case_sensitive_aliases)
        for item in candidate.preferences.technology_targets
    }
    matched_technologies = sorted(targets & job_technologies)
    technology_impact = min(
        len(matched_technologies) * config.technology_target_bonus,
        config.technology_target_max_bonus,
    )
    if technology_impact != 0:
        reasons.append(
            ScoreReason(
                rule_id="preference.technology-target",
                category=RuleCategory.PREFERENCE,
                impact=technology_impact,
                explanation="The job mentions technologies the candidate wants to work with.",
                evidence=matched_technologies,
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

    return PreferenceAssessment(
        adjustment=sum(reason.impact for reason in reasons),
        reasons=tuple(reasons),
        risks=tuple(risks),
    )

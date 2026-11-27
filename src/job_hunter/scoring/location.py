"""Location compatibility driven by each candidate's preferences."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from job_hunter.config.models import BusinessRules, LocationGroupRule
from job_hunter.domain.enums import PriorityLevel, RuleCategory, WorkMode
from job_hunter.domain.models import (
    CandidateProfileVersion,
    JobPosting,
    Location,
    ScoreReason,
)
from job_hunter.scoring.normalization import normalize_text

_REMOTE_BRAZIL_EXPLANATION = "The job explicitly supports remote work in Brazil."
_REMOTE_UNCONFIRMED_EXPLANATION = (
    "The job is remote, but remote availability for Brazil is not confirmed."
)


@dataclass(frozen=True, slots=True)
class LocationAssessment:
    """Location score with its explanation, review reasons and risks."""

    score: float
    reasons: tuple[ScoreReason, ...]
    review_reasons: tuple[str, ...]
    risks: tuple[str, ...]


def priority_score(priority: PriorityLevel) -> float:
    return {
        PriorityLevel.VERY_HIGH: 100.0,
        PriorityLevel.HIGH: 90.0,
        PriorityLevel.MEDIUM: 70.0,
        PriorityLevel.LOW: 50.0,
        PriorityLevel.VERY_LOW: 30.0,
    }[priority]


def matching_location_group(
    location: Location, groups: Sequence[LocationGroupRule]
) -> LocationGroupRule | None:
    """Return the first group listing the city; country and state only count when informed."""

    city = normalize_text(location.city or "")
    if not city:
        return None
    for group in groups:
        if (
            location.country_code is not None
            and group.country_code.casefold() != location.country_code.casefold()
        ):
            continue
        if (
            location.state_code is not None
            and group.state_code.casefold() != location.state_code.casefold()
        ):
            continue
        for configured_city in group.cities:
            names = [configured_city.canonical_name, *configured_city.aliases]
            if any(city == normalize_text(name) for name in names):
                return group
    return None


def assess_location(
    job: JobPosting,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> LocationAssessment:
    """Score location compatibility; no outcome eliminates the job."""

    modes = rules.work_modes
    preferences = candidate.preferences
    location = job.location
    work_mode = job.work_mode
    risks: list[str] = []
    reviews: list[str] = []

    if work_mode is WorkMode.REMOTE:
        brazilian_groups = [item for item in rules.location_groups if item.country_code == "BR"]
        regional_group = (
            matching_location_group(location, brazilian_groups)
            if location.country_code is None
            else None
        )
        if (
            location.country_code == "BR"
            and preferences.remote_brazil
            and modes.remote_brazil_enabled
        ):
            score = 100.0
            explanation = _REMOTE_BRAZIL_EXPLANATION
        elif regional_group is not None:
            score = 100.0
            explanation = (
                f"The job is remote and the city belongs to '{regional_group.label}', "
                "so remote availability in Brazil is assumed."
            )
        else:
            score = 45.0
            explanation = _REMOTE_UNCONFIRMED_EXPLANATION
            reviews.append(explanation)
    elif (work_mode is WorkMode.HYBRID and not preferences.hybrid_enabled) or (
        work_mode is WorkMode.ONSITE and not preferences.onsite_enabled
    ):
        score = modes.disabled_work_mode_location_score
        explanation = f"The work mode {work_mode.value} is outside the candidate's preferences."
        risks.append(f"Work mode outside preferences: {work_mode.value}.")
    else:
        accepted = [
            item
            for item in rules.location_groups
            if item.id in preferences.accepted_location_group_ids
        ]
        group = (
            matching_location_group(location, accepted)
            if _work_mode_allows_groups(work_mode, rules)
            else None
        )
        if group is not None:
            score = priority_score(group.priority)
            explanation = f"The city belongs to configured location group '{group.id}'."
            if location.state_code is None:
                explanation += " The state was not informed by the source."
            if work_mode is WorkMode.UNKNOWN:
                explanation += " The work mode was not informed."
        elif not location.city and not location.country_code:
            score = 30.0
            explanation = "The job location is not informed; the job remains eligible."
            if modes.other_locations_require_review:
                reviews.append(explanation)
        else:
            score = 30.0 if modes.other_locations_keep_eligible else 0.0
            explanation = "The location is outside the candidate's accepted groups."
            if modes.other_locations_keep_eligible:
                explanation += " The job remains eligible."
            if modes.other_locations_require_review:
                reviews.append(explanation)

    reason = ScoreReason(
        rule_id="location.compatibility",
        category=RuleCategory.LOCATION,
        impact=score,
        explanation=explanation,
        evidence=[
            location.city or "unknown",
            location.state_code or "unknown",
            work_mode.value,
        ],
    )
    return LocationAssessment(
        score=score,
        reasons=(reason,),
        review_reasons=tuple(reviews),
        risks=tuple(risks),
    )


def _work_mode_allows_groups(work_mode: WorkMode, rules: BusinessRules) -> bool:
    if work_mode is WorkMode.HYBRID:
        return rules.work_modes.hybrid_in_accepted_groups_enabled
    if work_mode is WorkMode.ONSITE:
        return rules.work_modes.onsite_in_accepted_groups_enabled
    return True

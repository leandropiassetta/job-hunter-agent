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
    """Match a configured city or exact regional label, respecting known country and state."""

    city = normalize_text(location.city or "")
    region = normalize_text(location.region or "")
    if not city and not region:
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
        # Some public sources put the region name in the same field as the city.
        # Prefer a specific city over a conflicting free-text region.
        if (city or region) == normalize_text(group.label):
            return group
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
    extra_reasons: list[ScoreReason] = []
    review_other_locations = (
        modes.other_locations_require_review and preferences.other_locations_require_review
    )

    if work_mode is WorkMode.REMOTE:
        brazilian_groups = [item for item in rules.location_groups if item.country_code == "BR"]
        regional_group = (
            matching_location_group(location, brazilian_groups)
            if location.country_code is None
            else None
        )
        if location.country_code != "BR" and regional_group is None:
            score = 45.0
            explanation = _REMOTE_UNCONFIRMED_EXPLANATION
            if review_other_locations:
                reviews.append(explanation)
        elif not preferences.remote_brazil or not modes.remote_brazil_enabled:
            score = modes.disabled_work_mode_location_score
            explanation = "Remote work in Brazil is deprioritized by the candidate or policy."
            risks.append(explanation)
        else:
            score = priority_score(modes.remote_brazil_priority)
            explanation = (
                f"The job is remote and the location matches '{regional_group.label}', "
                "so remote availability in Brazil is assumed."
                if regional_group is not None
                else _REMOTE_BRAZIL_EXPLANATION
            )
    elif (work_mode is WorkMode.HYBRID and not preferences.hybrid_enabled) or (
        work_mode is WorkMode.ONSITE and not preferences.onsite_enabled
    ):
        score = modes.disabled_work_mode_location_score
        explanation = f"The work mode {work_mode.value} is outside the candidate's preferences."
        risks.append(f"Work mode outside preferences: {work_mode.value}.")
        if modes.disabled_work_mode_requires_review:
            # ADR-0026: preferences never eliminate; the job asks for review.
            review = (
                f"The work mode {work_mode.value} is disabled in the candidate's preferences "
                "and requires human review."
            )
            reviews.append(review)
            extra_reasons.append(
                ScoreReason(
                    rule_id="location.work-mode-disabled",
                    category=RuleCategory.LOCATION,
                    impact=0,
                    explanation=review,
                    evidence=[work_mode.value],
                )
            )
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
            explanation = f"The location matches configured group '{group.id}'."
            if location.state_code is None:
                explanation += " The state was not informed by the source."
            if work_mode is WorkMode.UNKNOWN:
                explanation += " The work mode was not informed."
        elif not any((location.city, location.region, location.state_code, location.country_code)):
            score = 30.0
            explanation = "The job location is not informed; the job remains eligible."
            if review_other_locations:
                reviews.append(explanation)
        else:
            score = 30.0 if modes.other_locations_keep_eligible else 0.0
            explanation = "The reported location does not match the candidate's accepted groups."
            if modes.other_locations_keep_eligible:
                explanation += " The job remains eligible."
            if review_other_locations:
                reviews.append(explanation)

    reason = ScoreReason(
        rule_id="location.compatibility",
        category=RuleCategory.LOCATION,
        impact=score,
        explanation=explanation,
        evidence=[
            location.city or location.region or "unknown",
            location.state_code or "unknown",
            location.country_code or "unknown",
            work_mode.value,
        ],
    )
    return LocationAssessment(
        score=score,
        reasons=(reason, *extra_reasons),
        review_reasons=tuple(reviews),
        risks=tuple(risks),
    )


def _work_mode_allows_groups(work_mode: WorkMode, rules: BusinessRules) -> bool:
    if work_mode is WorkMode.HYBRID:
        return rules.work_modes.hybrid_in_accepted_groups_enabled
    if work_mode is WorkMode.ONSITE:
        return rules.work_modes.onsite_in_accepted_groups_enabled
    return True

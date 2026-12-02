"""One-field sensitivity of deterministic-scorer-5 (ADR-0026 test plan).

Starting from the same fictitious job and profile, each projected field and
each preference changes alone; only the expected score dimensions may move, and
an unknown field never scores below a known incompatible value nor adds a risk.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

import pytest
from tests.scoring_scenarios import REFERENCE_TIME, build_job, candidate_19a

from job_hunter.config.models import BusinessRules
from job_hunter.domain.enums import ContractType, PriorityLevel, Seniority, WorkMode
from job_hunter.domain.models import (
    CandidateProfileVersion,
    JobPosting,
    Location,
    RolePreference,
    ScoreEvaluation,
    TechnologyPreference,
)
from job_hunter.scoring.scorer import DeterministicScorer

_DIMENSIONS = ("direct_fit_score", "transferability_score", "location_score", "freshness_score")
_SAO_PAULO = Location(country_code="BR", state_code="SP", city="Sao Paulo")


def _base_job() -> JobPosting:
    return build_job(
        "base",
        requirements=["Python", "REST APIs", "Microservices"],
        location=_SAO_PAULO,
        work_mode=WorkMode.HYBRID,
    )


def _candidate() -> CandidateProfileVersion:
    base = candidate_19a()
    return base.model_copy(
        update={
            "preferences": base.preferences.model_copy(
                update={"accepted_contract_types": [ContractType.CLT]}
            )
        }
    )


def _score(
    job: JobPosting, rules: BusinessRules, candidate: CandidateProfileVersion
) -> ScoreEvaluation:
    return DeterministicScorer().score(job, candidate, rules, evaluated_at=REFERENCE_TIME)


def _moved(base: ScoreEvaluation, changed: ScoreEvaluation) -> set[str]:
    return {name for name in _DIMENSIONS if getattr(base, name) != getattr(changed, name)}


# field: (known compatible-breaking value, unknown value, dimensions allowed to move)
_JOB_FIELDS: dict[str, tuple[Any, Any, set[str]]] = {
    "work_mode": (WorkMode.ONSITE, WorkMode.UNKNOWN, {"location_score"}),
    "location": (
        Location(country_code="BR", state_code="PE", city="Recife"),
        Location(),
        {"location_score"},
    ),
    "seniority": (Seniority.JUNIOR, Seniority.UNKNOWN, set()),
    "contract_type": (ContractType.PJ, ContractType.UNKNOWN, set()),
    "job_language": ("de", None, set()),
    "published_at": (REFERENCE_TIME - timedelta(days=90), None, {"freshness_score"}),
}


@pytest.mark.parametrize("field", sorted(_JOB_FIELDS))
def test_each_job_field_moves_only_its_dimensions(rules: BusinessRules, field: str) -> None:
    known, unknown, allowed = _JOB_FIELDS[field]
    candidate = _candidate()
    base = _score(_base_job(), rules, candidate)

    with_known = _score(_base_job().model_copy(update={field: known}), rules, candidate)
    with_unknown = _score(_base_job().model_copy(update={field: unknown}), rules, candidate)

    assert _moved(base, with_known) <= allowed
    assert _moved(base, with_unknown) <= allowed
    assert with_known.priority_score < base.priority_score
    # Unknown is not negative: never below a known incompatible value.
    assert with_unknown.priority_score >= with_known.priority_score
    assert set(with_unknown.risks) <= set(base.risks)


def _preferences(candidate: CandidateProfileVersion, **changes: Any) -> CandidateProfileVersion:
    return candidate.model_copy(
        update={"preferences": candidate.preferences.model_copy(update=changes)}
    )


_PREFERENCES: dict[str, tuple[dict[str, Any], set[str]]] = {
    "hybrid_enabled": ({"hybrid_enabled": False}, {"location_score"}),
    "accepted_location_group_ids": ({"accepted_location_group_ids": []}, {"location_score"}),
    "accepted_seniorities": ({"accepted_seniorities": [Seniority.JUNIOR]}, set()),
    "accepted_contract_types": ({"accepted_contract_types": [ContractType.PJ]}, set()),
    "technology_targets": ({"technology_targets": []}, set()),
}


@pytest.mark.parametrize("preference", sorted(_PREFERENCES))
def test_each_preference_moves_only_its_dimensions(rules: BusinessRules, preference: str) -> None:
    changes, allowed = _PREFERENCES[preference]
    base = _score(_base_job(), rules, _candidate())

    changed = _score(_base_job(), rules, _preferences(_candidate(), **changes))

    assert _moved(base, changed) <= allowed
    assert changed.priority_score < base.priority_score
    assert changed.active_for_application


def test_role_preference_moves_only_the_priority(rules: BusinessRules) -> None:
    base = _score(_base_job(), rules, _candidate())
    other = _candidate().model_copy(
        update={
            "role_preference": [RolePreference(role="Data Engineer", priority=PriorityLevel.HIGH)]
        }
    )

    changed = _score(_base_job(), rules, other)

    assert _moved(base, changed) == set()
    assert changed.priority_score < base.priority_score


def test_preferred_technology_target_only_adds_priority(rules: BusinessRules) -> None:
    candidate = _preferences(
        _candidate(),
        technology_targets=[TechnologyPreference(technology="Rust", priority=PriorityLevel.HIGH)],
    )
    base = _score(_base_job(), rules, _candidate())

    changed = _score(_base_job(), rules, candidate)

    assert _moved(base, changed) == set()
    assert changed.priority_score < base.priority_score

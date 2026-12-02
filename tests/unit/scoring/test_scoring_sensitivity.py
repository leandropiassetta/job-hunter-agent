"""One-field sensitivity of deterministic-scorer-5 (ADR-0026 test plan).

Starting from the same fictitious job and profile, each projected field and
each preference changes alone; only the expected score dimensions may move, and
an unknown field never scores below a known incompatible value nor adds a risk.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from tests.scoring_scenarios import BASE_DESCRIPTION, REFERENCE_TIME, build_job, candidate_19a

from job_hunter.config.models import BusinessRules
from job_hunter.domain.enums import (
    ContractType,
    PriorityLevel,
    RuleCategory,
    SalaryPeriod,
    SalaryReferenceType,
    Seniority,
    ValueBasis,
    WorkMode,
)
from job_hunter.domain.models import (
    CandidateProfileVersion,
    JobPosting,
    Location,
    RolePreference,
    SalaryExpectation,
    SalaryRange,
    SalaryReference,
    ScoreEvaluation,
    ScoreReason,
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
            ),
            "salary_expectation": SalaryExpectation(
                configured=True, ranges=[_salary(15000, 20000)]
            ),
        }
    )


def _salary(minimum: int, maximum: int) -> SalaryRange:
    return SalaryRange(
        currency="BRL",
        period=SalaryPeriod.MONTHLY,
        minimum=Decimal(minimum),
        maximum=Decimal(maximum),
        contract_type=ContractType.CLT,
        value_basis=ValueBasis.GROSS,
    )


def _score(
    job: JobPosting, rules: BusinessRules, candidate: CandidateProfileVersion
) -> ScoreEvaluation:
    return DeterministicScorer().score(job, candidate, rules, evaluated_at=REFERENCE_TIME)


def _moved(base: ScoreEvaluation, changed: ScoreEvaluation) -> set[str]:
    return {name for name in _DIMENSIONS if getattr(base, name) != getattr(changed, name)}


def _reason_delta(base: ScoreEvaluation, changed: ScoreEvaluation) -> set[str]:
    before = {(item.rule_id, item.impact, item.explanation) for item in base.reasons}
    after = {(item.rule_id, item.impact, item.explanation) for item in changed.reasons}
    return {rule_id for rule_id, _, _ in before ^ after}


def _location(**changes: Any) -> dict[str, Any]:
    return {"location": _SAO_PAULO.model_copy(update=changes)}


@dataclass(frozen=True)
class _Field:
    known: dict[str, Any]
    # Lists and required texts have no unknown state: an empty list is an observation.
    unknown: dict[str, Any] | None
    dimensions: frozenset[str]
    rules: tuple[str, ...]
    base: dict[str, Any] = field(default_factory=dict)


_LOCATION = frozenset({"location_score"})
_LOCATION_RULES = ("location.compatibility",)
_JOB_FIELDS: dict[str, _Field] = {
    "country_code": _Field(
        _location(country_code="PT"), _location(country_code=None), _LOCATION, _LOCATION_RULES
    ),
    "state_code": _Field(
        _location(state_code="RJ"), _location(state_code=None), _LOCATION, _LOCATION_RULES
    ),
    "city": _Field(_location(city="Campinas"), _location(city=None), _LOCATION, _LOCATION_RULES),
    "region": _Field(
        _location(city=None, region="Interior"),
        _location(city=None, region=None),
        _LOCATION,
        _LOCATION_RULES,
        base=_location(city=None, region="Grande São Paulo"),
    ),
    "work_mode": _Field(
        {"work_mode": WorkMode.ONSITE},
        {"work_mode": WorkMode.UNKNOWN},
        _LOCATION,
        ("location.compatibility", "location.work-mode-disabled"),
    ),
    "seniority": _Field(
        {"seniority": Seniority.JUNIOR},
        {"seniority": Seniority.UNKNOWN},
        frozenset(),
        ("preference.seniority-outside-accepted",),
    ),
    "contract_type": _Field(
        {"contract_type": ContractType.PJ},
        {"contract_type": ContractType.UNKNOWN},
        frozenset(),
        ("preference.contract-outside-accepted",),
    ),
    "job_language": _Field(
        {"job_language": "de"},
        {"job_language": None},
        frozenset(),
        ("language.",),
    ),
    "published_at": _Field(
        {"published_at": REFERENCE_TIME - timedelta(days=90)},
        {"published_at": None},
        frozenset({"freshness_score"}),
        ("freshness.",),
    ),
    "salary_references": _Field(
        {
            "salary_references": [
                SalaryReference(
                    reference_type=SalaryReferenceType.JOB_ADVERTISED,
                    salary_range=_salary(8000, 10000),
                )
            ]
        },
        None,
        frozenset(),
        ("preference.advertised-salary-below-minimum",),
    ),
    "title": _Field(
        {"title": "Sales Executive"},
        None,
        frozenset({"direct_fit_score", "transferability_score"}),
        ("direct.role.", "transferability.", "gap.", "preference.role-target"),
    ),
    "description": _Field(
        {"description": f"{BASE_DESCRIPTION} Advanced English is required."},
        None,
        frozenset(),
        ("risk.mandatory-english-unknown",),
    ),
    "requirements": _Field(
        {"requirements": ["Go", "Kubernetes"]},
        None,
        frozenset({"direct_fit_score", "transferability_score"}),
        ("direct.", "gap.", "transferability.", "preference.technology-target"),
    ),
}


# Neutral result of each unknown field (F20D-006): the exact value the scorer
# must give when the field is not informed, never a partial penalty.
_Neutral = Callable[[BusinessRules, ScoreEvaluation, ScoreEvaluation], dict[str, float]]
_SAME_PRIORITY: _Neutral = lambda rules, base, uninformed: {  # noqa: E731
    "priority_score": base.priority_score
}
_UNINFORMED_LOCATION: _Neutral = lambda rules, base, uninformed: {  # noqa: E731
    "location_score": uninformed.location_score
}
_NEUTRAL: dict[str, _Neutral] = {
    "country_code": _SAME_PRIORITY,
    "state_code": _SAME_PRIORITY,
    "city": _UNINFORMED_LOCATION,
    "region": _UNINFORMED_LOCATION,
    "work_mode": _SAME_PRIORITY,
    "seniority": _SAME_PRIORITY,
    "contract_type": _SAME_PRIORITY,
    "job_language": lambda rules, base, uninformed: {
        "priority_score": base.priority_score
        - rules.job_language.preferred_priority_bonus
        + rules.job_language.unknown_language_priority_bonus
    },
    "published_at": lambda rules, base, uninformed: {
        "freshness_score": rules.freshness_unknown.score
    },
}


def test_every_unknown_field_has_a_neutral_expectation() -> None:
    assert set(_NEUTRAL) == {name for name, spec in _JOB_FIELDS.items() if spec.unknown}


def _new_reasons(base: ScoreEvaluation, changed: ScoreEvaluation) -> list[ScoreReason]:
    before = {(item.rule_id, item.impact, item.explanation) for item in base.reasons}
    return [
        item
        for item in changed.reasons
        if (item.rule_id, item.impact, item.explanation) not in before
    ]


def _allowed(rule_ids: set[str], prefixes: tuple[str, ...]) -> bool:
    return all(rule_id.startswith(prefixes) for rule_id in rule_ids)


@pytest.mark.parametrize("name", sorted(_JOB_FIELDS))
def test_each_job_field_moves_only_its_dimensions_and_reasons(
    rules: BusinessRules, name: str
) -> None:
    spec = _JOB_FIELDS[name]
    candidate = _candidate()
    base_job = _base_job().model_copy(update=spec.base)
    base = _score(base_job, rules, candidate)

    with_known = _score(base_job.model_copy(update=spec.known), rules, candidate)

    assert _moved(base, with_known) <= spec.dimensions
    assert _reason_delta(base, with_known)
    assert _allowed(_reason_delta(base, with_known), spec.rules)
    assert with_known.priority_score < base.priority_score
    if spec.unknown is not None:
        with_unknown = _score(base_job.model_copy(update=spec.unknown), rules, candidate)
        assert _moved(base, with_unknown) <= spec.dimensions
        assert _allowed(_reason_delta(base, with_unknown), spec.rules)
        # Unknown is not negative: exactly the neutral result, never below a known
        # incompatible value, no new risk and no new penalizing reason.
        uninformed = _score(base_job.model_copy(update={"location": Location()}), rules, candidate)
        for attribute, expected in _NEUTRAL[name](rules, base, uninformed).items():
            assert getattr(with_unknown, attribute) == pytest.approx(expected), attribute
        assert with_unknown.priority_score >= with_known.priority_score
        assert set(with_unknown.risks) <= set(base.risks)
        new_reasons = _new_reasons(base, with_unknown)
        assert all(item.category is not RuleCategory.RISK for item in new_reasons)
        assert all(item.impact >= 0 for item in new_reasons)
        # ScoreReason.impact is the dimension score itself for these reasons
        # (F20D-008): an unknown value never takes them below the neutral score.
        for item in new_reasons:
            if item.rule_id == "location.compatibility":
                assert item.impact >= uninformed.location_score
            if item.rule_id.startswith("freshness."):
                assert item.impact >= rules.freshness_unknown.score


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

"""Regression of the recreated 19A scenarios under deterministic-scorer-5.

``deterministic-scorer-4`` values were recorded from the same builders before
the change (scratch evaluation of 2026-12-02); only s04 (F19A-001) and s09
(F19A-002) may change, as ADR-0026 intends.
"""

from __future__ import annotations

import pytest
from tests.scoring_scenarios import REFERENCE_TIME, candidate_19a, scenarios_19a

from job_hunter.config.models import BusinessRules
from job_hunter.domain.enums import Recommendation
from job_hunter.scoring.scorer import DeterministicScorer

# scenario: (scorer-4 score, scorer-4 recommendation, scorer-5 score, scorer-5 recommendation)
_EXPECTED = {
    "s01": (86.0, Recommendation.HIGH_PRIORITY, 86.0, Recommendation.HIGH_PRIORITY),
    "s02": (78.0, Recommendation.HIGH_PRIORITY, 78.0, Recommendation.HIGH_PRIORITY),
    "s03": (35.0, Recommendation.LOW_PRIORITY, 35.0, Recommendation.LOW_PRIORITY),
    "s04": (89.2, Recommendation.HIGH_PRIORITY, 87.5, Recommendation.HIGH_PRIORITY),
    "s05": (86.0, Recommendation.HIGH_PRIORITY, 86.0, Recommendation.HIGH_PRIORITY),
    "s06": (86.0, Recommendation.HIGH_PRIORITY, 86.0, Recommendation.HIGH_PRIORITY),
    "s07": (75.0, Recommendation.REVIEW, 75.0, Recommendation.REVIEW),
    "s08": (84.0, Recommendation.HIGH_PRIORITY, 84.0, Recommendation.HIGH_PRIORITY),
    "s09": (70.0, Recommendation.APPLY, 70.0, Recommendation.REVIEW),
    "s10": (70.0, Recommendation.REVIEW, 70.0, Recommendation.REVIEW),
    "s11": (76.0, Recommendation.HIGH_PRIORITY, 76.0, Recommendation.HIGH_PRIORITY),
    "s12": (0.0, Recommendation.CLOSED, 0.0, Recommendation.CLOSED),
}


@pytest.mark.parametrize("scenario", sorted(_EXPECTED))
def test_scenario_score_and_recommendation(rules: BusinessRules, scenario: str) -> None:
    _, previous, score, recommendation = _EXPECTED[scenario]

    evaluation = DeterministicScorer().score(
        scenarios_19a()[scenario], candidate_19a(), rules, evaluated_at=REFERENCE_TIME
    )

    assert (evaluation.priority_score, evaluation.recommendation) == (score, recommendation)
    if scenario not in {"s04", "s09"}:
        assert recommendation is previous
    assert evaluation.interview_potential_heuristic is None


def test_s04_studied_kotlin_is_no_longer_a_strength(rules: BusinessRules) -> None:
    evaluation = DeterministicScorer().score(
        scenarios_19a()["s04"], candidate_19a(), rules, evaluated_at=REFERENCE_TIME
    )

    assert "technology:kotlin" not in evaluation.direct_matches
    assert "technology:kotlin (study)" in evaluation.transferable_skills


def test_s09_disabled_onsite_requires_review_and_stays_listed(rules: BusinessRules) -> None:
    evaluation = DeterministicScorer().score(
        scenarios_19a()["s09"], candidate_19a(), rules, evaluated_at=REFERENCE_TIME
    )

    assert evaluation.recommendation is Recommendation.REVIEW
    assert evaluation.active_for_application
    assert any("onsite is disabled" in item for item in evaluation.review_reasons)

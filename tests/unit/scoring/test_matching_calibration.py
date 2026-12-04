"""Matching calibration of ADR-0026 (policy revision 4, deterministic-scorer-5)."""

from __future__ import annotations

from typing import Any

import pytest
from tests.scoring_scenarios import REFERENCE_TIME, build_job, candidate_19a

from job_hunter.config.models import BusinessRules
from job_hunter.domain.enums import EvidenceType, Recommendation, WorkMode
from job_hunter.domain.models import (
    CandidateProfileVersion,
    JobPosting,
    Location,
    ScoreEvaluation,
    SkillEvidence,
)
from job_hunter.scoring.job_requirements import requires_relocation
from job_hunter.scoring.scorer import DeterministicScorer

_PROFESSIONAL_PYTHON = SkillEvidence(
    skill="Python", evidence_type=EvidenceType.PROFESSIONAL, professionally_validated=True
)
_REQUIREMENTS = ["Python", "REST APIs", "Microservices"]


def _skill(name: str, evidence_type: EvidenceType, *, validated: bool = False) -> SkillEvidence:
    return SkillEvidence(
        skill=name, evidence_type=evidence_type, professionally_validated=validated
    )


def _rules(rules: BusinessRules, changes: dict[str, dict[str, Any]]) -> BusinessRules:
    payload = rules.model_dump(mode="python")
    for path, values in changes.items():
        section = payload
        for key in path.split("."):
            section = section[key]
        section.update(values)
    return BusinessRules.model_validate(payload)


def _score(
    job: JobPosting, rules: BusinessRules, candidate: CandidateProfileVersion | None = None
) -> ScoreEvaluation:
    return DeterministicScorer().score(
        job, candidate or candidate_19a(), rules, evaluated_at=REFERENCE_TIME
    )


def _non_professional(evaluation: ScoreEvaluation) -> list[Any]:
    return [
        reason
        for reason in evaluation.reasons
        if reason.rule_id == "transferability.technology.non-professional"
    ]


# F19A-001: direct fit only from professionally validated evidence.


def test_studied_technology_is_transferable_and_not_a_direct_match(
    rules: BusinessRules,
) -> None:
    job = build_job("kotlin", requirements=[*_REQUIREMENTS, "Nice to have: Kotlin, Scala"])

    evaluation = _score(job, rules)

    assert "technology:kotlin" not in evaluation.direct_matches
    assert "technology:python" in evaluation.direct_matches
    assert "technology:kotlin (study)" in evaluation.transferable_skills
    [reason] = _non_professional(evaluation)
    assert reason.evidence == ["kotlin (study)"]
    assert reason.impact == rules.scoring.technology.non_professional_match_points
    direct = next(r for r in evaluation.reasons if r.rule_id == "direct.technology.matches")
    assert direct.evidence == ["python"]


def test_professional_experience_wins_over_study_of_the_same_technology(
    rules: BusinessRules,
) -> None:
    skills = [
        _skill("Kotlin", EvidenceType.STUDY),
        _skill("kotlin", EvidenceType.PROFESSIONAL, validated=True),
        _PROFESSIONAL_PYTHON,
    ]
    job = build_job("kotlin", requirements=[*_REQUIREMENTS, "Kotlin"])

    evaluation = _score(job, rules, candidate_19a(skills))

    assert "technology:kotlin" in evaluation.direct_matches
    assert _non_professional(evaluation) == []


def test_aliases_group_evidence_before_deciding_professional_fit(rules: BusinessRules) -> None:
    skills = [
        _skill("Python", EvidenceType.STUDY),
        _skill("FastAPI", EvidenceType.PROFESSIONAL, validated=True),
    ]
    job = build_job("alias", requirements=_REQUIREMENTS)

    evaluation = _score(job, rules, candidate_19a(skills))

    assert "technology:python" in evaluation.direct_matches
    assert _non_professional(evaluation) == []


def test_every_non_professional_origin_is_listed(rules: BusinessRules) -> None:
    skills = [
        _PROFESSIONAL_PYTHON,
        _skill("Kotlin", EvidenceType.STUDY),
        _skill("kotlin", EvidenceType.PROJECT),
        _skill("Rust", EvidenceType.PROFESSIONAL),
    ]
    job = build_job("origins", requirements=[*_REQUIREMENTS, "Kotlin", "Rust"])

    evaluation = _score(job, rules, candidate_19a(skills))

    assert "technology:kotlin (project, study)" in evaluation.transferable_skills
    assert "technology:rust (professional)" in evaluation.transferable_skills
    assert not {"technology:kotlin", "technology:rust"} & set(evaluation.direct_matches)


@pytest.mark.parametrize(
    ("points", "maximum", "technologies", "expected"),
    [
        (5, 15, 2, 10),
        (5, 15, 3, 15),
        (5, 15, 4, 15),
        (7, 15, 2, 14),
        (5, 9, 2, 9),
        (0, 15, 3, 0),
    ],
)
def test_non_professional_points_and_ceiling_are_configured(
    rules: BusinessRules, points: float, maximum: float, technologies: int, expected: float
) -> None:
    names = ["Kotlin", "Scala", "Rust", "Elixir"][:technologies]
    skills = [_PROFESSIONAL_PYTHON, *(_skill(name, EvidenceType.STUDY) for name in names)]
    job = build_job("ceiling", requirements=[*_REQUIREMENTS, *names])
    configured = _rules(
        rules,
        {
            "scoring.technology": {
                "non_professional_match_points": points,
                "maximum_non_professional_points": maximum,
            }
        },
    )
    baseline = _rules(
        rules,
        {
            "scoring.technology": {
                "non_professional_match_points": 0,
                "maximum_non_professional_points": 0,
            }
        },
    )

    evaluation = _score(job, configured, candidate_19a(skills))
    reference = _score(job, baseline, candidate_19a(skills))

    assert evaluation.transferability_score - reference.transferability_score == expected
    assert evaluation.direct_fit_score == reference.direct_fit_score
    assert evaluation.location_score == reference.location_score
    [reason] = _non_professional(evaluation)
    assert reason.impact == expected
    assert len(reason.evidence) == technologies


# F19A-002: a disabled work mode asks for human review without eliminating.


def _onsite(city: str = "Recife", state: str = "PE") -> JobPosting:
    return build_job(
        "onsite",
        requirements=_REQUIREMENTS,
        location=Location(country_code="BR", state_code=state, city=city),
        work_mode=WorkMode.ONSITE,
    )


def test_disabled_work_mode_requires_review(rules: BusinessRules) -> None:
    evaluation = _score(_onsite(), rules)

    assert evaluation.recommendation is Recommendation.REVIEW
    assert evaluation.human_review_required
    assert any("onsite" in item and "disabled" in item for item in evaluation.review_reasons)
    assert any(r.rule_id == "location.work-mode-disabled" for r in evaluation.reasons)
    assert evaluation.active_for_application


def test_disabled_work_mode_review_is_configurable(rules: BusinessRules) -> None:
    configured = _rules(rules, {"work_modes": {"disabled_work_mode_requires_review": False}})

    enabled = _score(_onsite(), rules)
    disabled = _score(_onsite(), configured)

    assert disabled.priority_score == enabled.priority_score
    assert disabled.location_score == enabled.location_score
    assert disabled.recommendation is Recommendation.APPLY
    assert not any(r.rule_id == "location.work-mode-disabled" for r in disabled.reasons)
    assert set(enabled.review_reasons) - set(disabled.review_reasons) == {
        next(r.explanation for r in enabled.reasons if r.rule_id == "location.work-mode-disabled")
    }


@pytest.mark.parametrize(("offset", "expected"), [(0, Recommendation.REVIEW), (0.01, None)])
def test_disabled_work_mode_review_respects_the_review_threshold(
    rules: BusinessRules, offset: float, expected: Recommendation | None
) -> None:
    score = _score(_onsite(), rules).priority_score
    configured = _rules(
        rules,
        {"scoring.thresholds": {"review": score + offset, "apply": 99, "high_priority": 99.5}},
    )

    evaluation = _score(_onsite(), configured)

    assert evaluation.human_review_required
    assert evaluation.recommendation is (expected or Recommendation.LOW_PRIORITY)


def test_enabled_work_mode_has_no_disabled_mode_review(rules: BusinessRules) -> None:
    hybrid = build_job(
        "hybrid",
        requirements=_REQUIREMENTS,
        location=Location(country_code="BR", state_code="SP", city="Sao Paulo"),
        work_mode=WorkMode.HYBRID,
    )

    evaluation = _score(hybrid, rules)

    assert not any(r.rule_id == "location.work-mode-disabled" for r in evaluation.reasons)
    assert evaluation.review_reasons == []


# Mandatory relocation: only configured obligation phrases without negation.

_TERMS = [
    "relocation required",
    "must relocate",
    "relocation is mandatory",
    "realocacao obrigatoria",
]
_NEGATIONS = ["no", "not", "nao", "sem", "without"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Relocation required to Lisbon.", True),
        ("You must relocate to Berlin within three months.", True),
        ("Relocation is mandatory.", True),
        ("Realocação obrigatória para Curitiba.", True),
        ("Relocation required; no visa sponsorship.", True),
        ("Relocation is not required.", False),
        ("No relocation required.", False),
        ("Realocação não obrigatória.", False),
        ("Relocation assistance available.", False),
        ("We offer relocation.", False),
        ("Relocation requiredness is unclear.", False),
        ("Remote work from anywhere in Brazil.", False),
    ],
)
@pytest.mark.parametrize("section", ["title", "description", "requirements"])
def test_relocation_phrases_are_matched_per_clause(text: str, expected: bool, section: str) -> None:
    job = build_job(
        "relocation",
        title=text if section == "title" else "Backend Engineer",
        description=text if section == "description" else "Fictitious backend role.",
        requirements=[text] if section == "requirements" else [],
    )

    assert requires_relocation(job, _TERMS, _NEGATIONS) is expected


def test_relocation_risk_follows_the_configured_lists(rules: BusinessRules) -> None:
    job = build_job("relocation", description="Fictitious role. Must move to Porto.")
    default = _score(job, rules)
    configured = _rules(
        rules, {"scoring.risk_rules": {"mandatory_relocation_terms": ["must move"]}}
    )
    without_negations = _rules(
        rules,
        {
            "scoring.risk_rules": {
                "mandatory_relocation_terms": ["must move"],
                "relocation_negation_terms": ["sem"],
            }
        },
    )
    negated = build_job("negated", description="Fictitious role. No, you must move to Porto.")

    assert not any(r.rule_id == "risk.mandatory-relocation" for r in default.reasons)
    relocation = _score(job, configured)
    assert any(r.rule_id == "risk.mandatory-relocation" for r in relocation.reasons)
    assert relocation.priority_score == pytest.approx(
        default.priority_score + rules.scoring.risk_rules.mandatory_relocation_adjustment
    )
    assert not any(
        r.rule_id == "risk.mandatory-relocation" for r in _score(negated, configured).reasons
    )
    assert any(
        r.rule_id == "risk.mandatory-relocation" for r in _score(negated, without_negations).reasons
    )


def test_unknown_relocation_is_never_a_risk(rules: BusinessRules) -> None:
    evaluation = _score(build_job("unknown", requirements=_REQUIREMENTS), rules)

    assert not any(r.rule_id == "risk.mandatory-relocation" for r in evaluation.reasons)


# Divergent sources and the interview indicator.


def test_source_conflicts_are_explained_and_require_review(rules: BusinessRules) -> None:
    job = build_job("conflict", requirements=_REQUIREMENTS).model_copy(
        update={
            "consolidation_conflicts": ["city", "work_mode"],
            "human_review_required": True,
        }
    )

    evaluation = _score(job, rules)

    reason = next(r for r in evaluation.reasons if r.rule_id == "review.source-conflict")
    assert reason.evidence == ["city", "work_mode"]
    assert reason.impact == 0
    assert reason.explanation in evaluation.review_reasons
    assert evaluation.recommendation is Recommendation.REVIEW


def test_new_evaluations_have_no_interview_indicator(rules: BusinessRules) -> None:
    evaluation = _score(build_job("indicator", requirements=_REQUIREMENTS), rules)

    assert evaluation.interview_potential_heuristic is None


def test_a_removed_relocation_term_stops_producing_the_risk(rules: BusinessRules) -> None:
    # F20D-003: replacing the list removes the former phrase, nothing else moves.
    job = build_job("removed", description="Fictitious role. Relocation required to Porto.")
    replaced = _rules(rules, {"scoring.risk_rules": {"mandatory_relocation_terms": ["must move"]}})

    with_default = _score(job, rules)
    with_replaced = _score(job, replaced)

    assert any(r.rule_id == "risk.mandatory-relocation" for r in with_default.reasons)
    assert not any(r.rule_id == "risk.mandatory-relocation" for r in with_replaced.reasons)
    assert with_replaced.priority_score == pytest.approx(
        with_default.priority_score - rules.scoring.risk_rules.mandatory_relocation_adjustment
    )
    for name in ("direct_fit_score", "transferability_score", "location_score", "freshness_score"):
        assert getattr(with_replaced, name) == getattr(with_default, name)
    assert {r.rule_id for r in with_default.reasons} - {
        r.rule_id for r in with_replaced.reasons
    } == {"risk.mandatory-relocation"}
    assert {r.rule_id for r in with_replaced.reasons} <= {r.rule_id for r in with_default.reasons}

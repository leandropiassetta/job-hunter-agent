"""Scoring policy regressions with the example configuration."""

from datetime import datetime

import pytest

from job_hunter.application.matching import ALGORITHM_VERSION
from job_hunter.application.mock_pipeline import MockPipelineResult
from job_hunter.config.models import BusinessRules
from job_hunter.domain.enums import EvidenceType, Seniority, WorkMode
from job_hunter.domain.models import (
    CandidateProfileVersion,
    JobPosting,
    Location,
    RolePreference,
    ScoreEvaluation,
    SkillEvidence,
)
from job_hunter.scoring.scorer import DeterministicScorer

_NO_TEXT_EVIDENCE: dict[str, object] = {
    "requirements": [],
    "technologies": [],
    "primary_technology": None,
}


def _job(result: MockPipelineResult, group_key: str, **updates: object) -> JobPosting:
    source = next(item for item in result.jobs if item.group_key == group_key)
    return source.model_copy(update=updates)


def _score(
    job: JobPosting,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> ScoreEvaluation:
    return DeterministicScorer().score(job, candidate, rules, evaluated_at=reference_time)


def test_example_policy_is_revision_three_and_algorithm_three(rules: BusinessRules) -> None:
    assert rules.revision == 3
    assert ALGORITHM_VERSION == "deterministic-scorer-3"


def test_florianopolis_hybrid_without_state_uses_accepted_region(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> None:
    job = _job(
        pipeline_result,
        "mock-lumen-frontend",
        location=Location(city="Florianópolis"),
        work_mode=WorkMode.HYBRID,
    )

    assert _score(job, candidate, rules, reference_time).location_score == 90


@pytest.mark.parametrize(
    "title", ["Pessoa Desenvolvedora Java", "Desenvolvedora Python", "Engenheira de Software"]
)
def test_portuguese_engineering_titles_are_roles(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
    title: str,
) -> None:
    job = _job(
        pipeline_result,
        "mock-lumen-frontend",
        title=title,
        description="Atuar no time de produto.",
        **_NO_TEXT_EVIDENCE,
    )

    rule_ids = {reason.rule_id for reason in _score(job, candidate, rules, reference_time).reasons}

    assert "direct.role.no-match" not in rule_ids
    assert any(rule_id.startswith("direct.role.") for rule_id in rule_ids)


def test_business_developer_is_not_an_engineering_role(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> None:
    job = _job(
        pipeline_result,
        "mock-lumen-frontend",
        title="Business Developer",
        description="Grow strategic partnerships in Latin America.",
        **_NO_TEXT_EVIDENCE,
    )

    rule_ids = {reason.rule_id for reason in _score(job, candidate, rules, reference_time).reasons}

    assert "direct.role.no-match" in rule_ids


def test_go_to_market_mention_is_not_go_evidence(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> None:
    job = _job(
        pipeline_result,
        "mock-nimbus-dotnet-backend",
        description="Partner with the go-to-market team.",
        **_NO_TEXT_EVIDENCE,
    )

    assert "technology:go" not in _score(job, candidate, rules, reference_time).direct_matches


def test_unknown_publication_date_is_neutral_by_default(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> None:
    job = _job(pipeline_result, "mock-aurora-go-backend", published_at=None)

    evaluation = _score(job, candidate, rules, reference_time)

    assert evaluation.freshness_score == 50
    assert not any("Publication date" in reason for reason in evaluation.review_reasons)


@pytest.mark.parametrize(
    ("description", "technology"),
    [
        ("Go above and beyond.", "go"),
        ("Go beyond expectations.", "go"),
        ("Experience with Go is not required.", "go"),
        ("Spring Boot is not required.", "java"),
        ("Node.js is not required.", "nodejs"),
        ("No experience with Java or Python is required.", "python"),
        ("Não é necessário conhecer Java.", "java"),
        ("Build a frontend in TypeScript.", "nodejs"),
    ],
)
def test_ambiguous_or_negated_technology_does_not_count_as_direct_fit(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
    description: str,
    technology: str,
) -> None:
    candidate = candidate.model_copy(
        update={
            "skill_evidence": [
                *candidate.skill_evidence,
                SkillEvidence(skill="Nodejs", evidence_type=EvidenceType.STUDY),
            ]
        }
    )
    job = _job(
        pipeline_result,
        "mock-aurora-go-backend",
        title="Backend Engineer",
        description=description,
        **_NO_TEXT_EVIDENCE,
    )
    evaluation = _score(job, candidate, rules, reference_time)

    assert technology in candidate.validated_skill_names()
    assert f"technology:{technology}" not in evaluation.direct_matches


def test_mixed_negated_and_positive_technology_in_same_clause(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> None:
    job = _job(
        pipeline_result,
        "mock-aurora-go-backend",
        title="Backend Engineer",
        description="Java is not required, but experience with Python is required.",
        **_NO_TEXT_EVIDENCE,
    )
    evaluation = _score(job, candidate, rules, reference_time)

    assert "technology:java" not in evaluation.direct_matches
    assert "technology:python" in evaluation.direct_matches


def test_role_target_is_not_evidence_of_experience(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> None:
    aspirant = candidate.model_copy(
        update={
            "role_preference": [RolePreference(role="Observability Engineer")],
            "evidence_text": None,
            "skill_evidence": [],
        }
    )
    job = _job(
        pipeline_result,
        "mock-aurora-go-backend",
        title="Backend Engineer",
        description="Work on observability.",
        **_NO_TEXT_EVIDENCE,
    )

    evaluation = _score(job, aspirant, rules, reference_time)

    assert "observability" not in evaluation.transferable_skills
    assert "Missing fundamental: observability." in evaluation.technical_gaps


def test_shared_technology_does_not_hide_explicit_requirement_or_reward_a_gap(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> None:
    python_candidate = candidate.model_copy(
        update={
            "skill_evidence": [
                skill for skill in candidate.skill_evidence if skill.skill != "Java"
            ],
        }
    )
    job = _job(
        pipeline_result,
        "mock-aurora-go-backend",
        title="Backend Engineer",
        description="Build REST APIs and distributed systems. One internal script uses Python.",
        **_NO_TEXT_EVIDENCE,
    )
    baseline = _score(job, python_candidate, rules, reference_time)
    java_job = job.model_copy(update={"description": f"{job.description} Java is required."})
    evaluation = _score(java_job, python_candidate, rules, reference_time)

    assert "technology:python" in evaluation.direct_matches
    assert "No validated professional evidence for required technology: java." in (
        evaluation.technical_gaps
    )
    assert evaluation.priority_score <= baseline.priority_score
    assert evaluation.active_for_application


@pytest.mark.parametrize(
    "description",
    [
        "Docker is optional. English fluency is not required.",
        "Não é necessário conhecer Docker. "
        "Our application process does not require fluent English.",
    ],
)
def test_optional_or_negated_fundamentals_and_english_are_not_required(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
    description: str,
) -> None:
    job = _job(
        pipeline_result,
        "mock-aurora-go-backend",
        title="Backend Engineer",
        description=description,
        **_NO_TEXT_EVIDENCE,
    )
    evaluation = _score(job, candidate, rules, reference_time)

    assert "cloud" not in evaluation.transferable_skills
    assert "Missing fundamental: cloud." not in evaluation.technical_gaps
    assert all(reason.rule_id != "risk.mandatory-english-unknown" for reason in evaluation.reasons)


def test_specialist_role_is_penalized_for_junior_preferences(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> None:
    junior = candidate.model_copy(
        update={
            "preferences": candidate.preferences.model_copy(
                update={"accepted_seniorities": [Seniority.JUNIOR, Seniority.MID]}
            )
        }
    )
    job = _job(pipeline_result, "mock-nimbus-dotnet-backend", seniority=Seniority.SPECIALIST)

    evaluation = _score(job, junior, rules, reference_time)

    reason = next(
        item
        for item in evaluation.reasons
        if item.rule_id == "preference.seniority-outside-accepted"
    )
    assert reason.impact == -10

"""Product scoring policy revision 2 with the example configuration."""

from datetime import datetime

import pytest

from job_hunter.application.matching import ALGORITHM_VERSION
from job_hunter.application.mock_pipeline import MockPipelineResult
from job_hunter.config.models import BusinessRules
from job_hunter.domain.enums import Seniority, WorkMode
from job_hunter.domain.models import (
    CandidateProfileVersion,
    JobPosting,
    Location,
    ScoreEvaluation,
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


def test_example_policy_is_revision_two_and_algorithm_two(rules: BusinessRules) -> None:
    assert rules.revision == 2
    assert ALGORITHM_VERSION == "deterministic-scorer-2"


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

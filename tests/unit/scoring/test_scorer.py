"""Regression tests for configurable and non-eliminatory scoring."""

from datetime import datetime

import pytest

from job_hunter.application.mock_pipeline import MockPipelineResult
from job_hunter.config.models import BusinessRules
from job_hunter.domain.enums import Recommendation, RuleCategory, Seniority
from job_hunter.domain.models import CandidateProfileVersion, JobPosting, Location
from job_hunter.scoring.scorer import DeterministicScorer


def _job(result: MockPipelineResult, group_key: str) -> JobPosting:
    return next(item for item in result.jobs if item.group_key == group_key)


def test_different_backend_stack_remains_recommended(
    pipeline_result: MockPipelineResult,
) -> None:
    job = _job(pipeline_result, "mock-nimbus-dotnet-backend")
    assert job.score is not None

    assert job.score.active_for_application
    assert job.score.recommended_despite_stack_difference
    assert job.score.recommendation in {
        Recommendation.HIGH_PRIORITY,
        Recommendation.APPLY,
        Recommendation.REVIEW,
    }
    assert job.score.transferability_score >= 60
    assert any("C#/.NET" in gap for gap in job.score.technical_gaps)
    assert "apis" in job.score.transferable_skills


def test_other_job_language_is_not_an_automatic_exclusion(
    pipeline_result: MockPipelineResult,
) -> None:
    job = _job(pipeline_result, "mock-nimbus-dotnet-backend")
    assert job.score is not None

    language_reason = next(
        reason for reason in job.score.reasons if reason.rule_id == "language.other-eligible"
    )
    assert language_reason.impact == 0
    assert job.score.active_for_application
    assert job.score.recommendation is not Recommendation.CLOSED


def test_remote_brazil_has_full_location_compatibility(
    pipeline_result: MockPipelineResult,
) -> None:
    job = _job(pipeline_result, "mock-aurora-go-backend")
    assert job.score is not None

    assert job.location.state_code == "SP"
    assert job.score.location_score == 100


def test_configured_city_group_applies_to_hybrid_job(
    pipeline_result: MockPipelineResult,
) -> None:
    job = _job(pipeline_result, "mock-lumen-frontend")
    assert job.score is not None

    assert job.location.city == "Sao Jose"
    assert job.score.location_score == 90
    assert job.score.recommended_despite_stack_difference


def test_location_group_can_be_expanded_without_code_change(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> None:
    payload = rules.model_dump(mode="python")
    payload["location_groups"][0]["cities"].append(
        {"canonical_name": "Joinville", "aliases": ["joinville"]}
    )
    expanded_rules = BusinessRules.model_validate(payload)
    source_job = _job(pipeline_result, "mock-lumen-frontend")
    joinville_job = source_job.model_copy(
        update={"location": Location(city="Joinville", state_code="SC", country_code="BR")}
    )

    evaluation = DeterministicScorer().score(
        joinville_job,
        candidate,
        expanded_rules,
        evaluated_at=reference_time,
    )

    assert evaluation.location_score == 90


def test_old_open_job_keeps_application_eligibility(
    pipeline_result: MockPipelineResult,
) -> None:
    job = _job(pipeline_result, "mock-orbita-ruby-backend")
    assert job.score is not None

    assert job.score.freshness_score == 0
    assert job.score.active_for_application
    assert job.score.recommendation is not Recommendation.CLOSED


def test_closed_job_is_preserved_but_not_active(
    pipeline_result: MockPipelineResult,
) -> None:
    job = _job(pipeline_result, "mock-zenite-python-closed")
    assert job.score is not None

    assert not job.score.active_for_application
    assert job.score.priority_score == 0
    assert job.score.recommendation is Recommendation.CLOSED
    assert any(reason.rule_id == "availability.closed" for reason in job.score.reasons)


def test_unknown_required_english_pauses_for_review(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> None:
    source_job = _job(pipeline_result, "mock-nimbus-dotnet-backend")
    english_job = source_job.model_copy(
        update={"requirements": [*source_job.requirements, "Advanced English required"]}
    )

    evaluation = DeterministicScorer().score(
        english_job,
        candidate,
        rules,
        evaluated_at=reference_time,
    )

    assert evaluation.human_review_required
    assert any("English" in reason for reason in evaluation.review_reasons)
    assert any(item.rule_id == "risk.mandatory-english-unknown" for item in evaluation.reasons)


def test_salary_expectation_does_not_filter_job(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> None:
    profile_payload = candidate.model_dump(mode="python")
    profile_payload["salary_expectation"] = {
        "configured": True,
        "ranges": [
            {
                "currency": "BRL",
                "period": "monthly",
                "minimum": 1000,
                "maximum": 2000,
                "contract_type": "full_time",
                "value_basis": "gross",
            }
        ],
    }
    candidate_with_lower_expectation = CandidateProfileVersion.model_validate(profile_payload)
    job = _job(pipeline_result, "mock-aurora-go-backend")

    evaluation = DeterministicScorer().score(
        job,
        candidate_with_lower_expectation,
        rules,
        evaluated_at=reference_time,
    )

    assert evaluation.active_for_application
    assert evaluation.recommendation is Recommendation.HIGH_PRIORITY


def test_every_score_has_explainable_reasons(
    pipeline_result: MockPipelineResult,
) -> None:
    for job in pipeline_result.jobs:
        assert job.score is not None
        assert job.score.reasons
        assert all(reason.rule_id and reason.explanation for reason in job.score.reasons)


def _precise_rules(rules: BusinessRules) -> BusinessRules:
    payload = rules.model_dump(mode="python")
    payload["scoring"]["technology"]["aliases"]["go"] = ["golang"]
    payload["scoring"]["technology"]["case_sensitive_aliases"] = {"go": ["Go"]}
    payload["scoring"]["case_sensitive_exclusions"] = ["go-to-market"]
    return BusinessRules.model_validate(payload)


@pytest.mark.parametrize(
    ("description", "detected"),
    [
        ("Partner with the go-to-market team.", False),
        ("Integrate with Google and MongoDB.", False),
        ("Build payment services in Go.", True),
    ],
)
def test_go_detection_is_precise(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
    description: str,
    detected: bool,
) -> None:
    job = _job(pipeline_result, "mock-nimbus-dotnet-backend").model_copy(
        update={
            "description": description,
            "requirements": [],
            "technologies": [],
            "primary_technology": None,
        }
    )

    evaluation = DeterministicScorer().score(
        job, candidate, _precise_rules(rules), evaluated_at=reference_time
    )

    assert ("technology:go" in evaluation.direct_matches) is detected


def test_preference_adjustments_change_priority_and_are_explained(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> None:
    job = _job(pipeline_result, "mock-nimbus-dotnet-backend").model_copy(
        update={"seniority": Seniority.SPECIALIST}
    )
    junior = candidate.model_copy(
        update={
            "preferences": candidate.preferences.model_copy(
                update={"accepted_seniorities": [Seniority.JUNIOR]}
            )
        }
    )
    payload = rules.model_dump(mode="python")
    payload["scoring"]["preferences"] = {
        "role_target_bonus": 0,
        "technology_target_bonus": 0,
        "technology_target_max_bonus": 0,
        "seniority_outside_accepted_adjustment": 0,
    }
    neutral_rules = BusinessRules.model_validate(payload)
    payload["scoring"]["preferences"]["seniority_outside_accepted_adjustment"] = -10
    penalized_rules = BusinessRules.model_validate(payload)

    neutral = DeterministicScorer().score(job, junior, neutral_rules, evaluated_at=reference_time)
    penalized = DeterministicScorer().score(
        job, junior, penalized_rules, evaluated_at=reference_time
    )

    assert penalized.priority_score == pytest.approx(neutral.priority_score - 10, abs=0.02)
    assert any(reason.category is RuleCategory.PREFERENCE for reason in penalized.reasons)
    assert "Job seniority 'specialist' is outside the accepted seniorities." in penalized.risks


def _rules_with(rules: BusinessRules, **sections: object) -> BusinessRules:
    payload = rules.model_dump(mode="python")
    payload.update(sections)
    return BusinessRules.model_validate(payload)


@pytest.mark.parametrize("requires_review", [False, True])
def test_unknown_publication_date_review_is_configurable(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
    requires_review: bool,
) -> None:
    configured = _rules_with(
        rules, freshness_unknown={"score": 50, "requires_review": requires_review}
    )
    job = _job(pipeline_result, "mock-aurora-go-backend").model_copy(update={"published_at": None})

    evaluation = DeterministicScorer().score(
        job, candidate, configured, evaluated_at=reference_time
    )

    assert evaluation.freshness_score == 50
    assert any("Publication date" in reason for reason in evaluation.review_reasons) is (
        requires_review
    )


def test_configured_english_terms_detect_fluent_in_english(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> None:
    payload = rules.model_dump(mode="python")
    payload["scoring"]["risk_rules"]["mandatory_english_terms"] = ["fluent in english"]
    source = _job(pipeline_result, "mock-nimbus-dotnet-backend")
    job = source.model_copy(update={"requirements": [*source.requirements, "Fluent in English"]})

    evaluation = DeterministicScorer().score(
        job, candidate, BusinessRules.model_validate(payload), evaluated_at=reference_time
    )

    assert any(item.rule_id == "risk.mandatory-english-unknown" for item in evaluation.reasons)

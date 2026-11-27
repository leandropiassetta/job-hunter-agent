"""Non-eliminatory adjustments from each candidate's preferences."""

import pytest

from job_hunter.application.mock_pipeline import MockPipelineResult
from job_hunter.config.models import BusinessRules
from job_hunter.domain.enums import RuleCategory, Seniority
from job_hunter.domain.models import CandidateProfileVersion, JobPosting, RolePreference
from job_hunter.scoring.preferences import assess_preferences
from job_hunter.scoring.signals import role_target_matches


def _nimbus(result: MockPipelineResult, **updates: object) -> JobPosting:
    source = next(item for item in result.jobs if item.group_key == "mock-nimbus-dotnet-backend")
    return source.model_copy(update=updates)


def _scoring(rules: BusinessRules, **preferences: float) -> BusinessRules:
    payload = rules.model_dump(mode="python")
    payload["scoring"]["preferences"] = {
        "role_target_bonus": 0,
        "technology_target_bonus": 0,
        "technology_target_max_bonus": 0,
        "seniority_outside_accepted_adjustment": 0,
        **preferences,
    }
    return BusinessRules.model_validate(payload)


def _candidate(
    candidate: CandidateProfileVersion, *, roles: list[str], **preferences: object
) -> CandidateProfileVersion:
    return candidate.model_copy(
        update={
            "role_preference": [RolePreference(role=role) for role in roles],
            "preferences": candidate.preferences.model_copy(update=preferences),
        }
    )


@pytest.mark.parametrize(
    ("title", "role", "expected"),
    [
        ("Software Engineer, Backend", "Backend Engineer", True),
        ("Desenvolvedor(a) Python Pleno", "Pessoa Desenvolvedora Python", True),
        ("Data Engineer", "Backend Engineer", False),
    ],
)
def test_role_target_matches_tokens_in_any_order_and_gender(
    title: str, role: str, expected: bool
) -> None:
    assert role_target_matches(title, role) is expected


def test_seniority_outside_accepted_is_penalized_not_excluded(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    junior = _candidate(candidate, roles=[], accepted_seniorities=[Seniority.JUNIOR, Seniority.MID])

    assessment = assess_preferences(
        _nimbus(pipeline_result, seniority=Seniority.SPECIALIST),
        junior,
        _scoring(rules, seniority_outside_accepted_adjustment=-10),
        job_technologies=frozenset(),
    )

    assert assessment.adjustment == -10
    assert [item.rule_id for item in assessment.reasons] == [
        "preference.seniority-outside-accepted"
    ]
    assert assessment.reasons[0].category is RuleCategory.PREFERENCE
    assert assessment.risks == ("Job seniority 'specialist' is outside the accepted seniorities.",)


def test_unknown_seniority_is_not_penalized(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    junior = _candidate(candidate, roles=[], accepted_seniorities=[Seniority.JUNIOR])

    assessment = assess_preferences(
        _nimbus(pipeline_result, seniority=Seniority.UNKNOWN),
        junior,
        _scoring(rules, seniority_outside_accepted_adjustment=-10),
        job_technologies=frozenset(),
    )

    assert assessment.adjustment == 0
    assert assessment.reasons == ()


def test_role_target_bonus_uses_the_job_title(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    assessment = assess_preferences(
        _nimbus(pipeline_result),
        _candidate(candidate, roles=["Backend Engineer"]),
        _scoring(rules, role_target_bonus=8),
        job_technologies=frozenset(),
    )

    assert assessment.adjustment == 8
    assert assessment.reasons[0].rule_id == "preference.role-target"


def test_technology_target_bonus_is_capped(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    targeted = _candidate(candidate, roles=[], technology_targets=["Go", "Python", "Rust"])

    assessment = assess_preferences(
        _nimbus(pipeline_result),
        targeted,
        _scoring(rules, technology_target_bonus=4, technology_target_max_bonus=8),
        job_technologies=frozenset({"go", "python", "rust"}),
    )

    assert assessment.adjustment == 8
    assert assessment.reasons[0].evidence == ["go", "python", "rust"]

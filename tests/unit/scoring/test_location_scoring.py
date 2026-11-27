"""Location compatibility driven by each candidate's preferences."""

import pytest

from job_hunter.application.mock_pipeline import MockPipelineResult
from job_hunter.config.models import BusinessRules
from job_hunter.domain.enums import WorkMode
from job_hunter.domain.models import CandidateProfileVersion, JobPosting, Location
from job_hunter.scoring.location import assess_location

_FLORIPA = Location(city="Florianopolis", state_code="SC", country_code="BR")


def _job_at(result: MockPipelineResult, location: Location, work_mode: WorkMode) -> JobPosting:
    source = next(item for item in result.jobs if item.group_key == "mock-lumen-frontend")
    return source.model_copy(update={"location": location, "work_mode": work_mode})


def _with_preferences(
    candidate: CandidateProfileVersion, **updates: object
) -> CandidateProfileVersion:
    return candidate.model_copy(
        update={"preferences": candidate.preferences.model_copy(update=updates)}
    )


def test_city_without_state_matches_an_accepted_group(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    job = _job_at(pipeline_result, Location(city="Florianopolis"), WorkMode.HYBRID)

    assessment = assess_location(job, candidate, rules)

    assert assessment.score == 90
    assert assessment.review_reasons == ()
    assert "state was not informed" in assessment.reasons[0].explanation


def test_known_city_requires_an_accepted_group(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    outsider = _with_preferences(candidate, accepted_location_group_ids=[])

    assessment = assess_location(
        _job_at(pipeline_result, _FLORIPA, WorkMode.HYBRID), outsider, rules
    )

    assert assessment.score == 30
    assert assessment.review_reasons


@pytest.mark.parametrize(
    "location",
    [
        Location(city="Sao Jose", state_code="PR", country_code="BR"),
        Location(city="Sao Jose", state_code="SC", country_code="US"),
    ],
)
def test_known_state_or_country_mismatch_blocks_the_group(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    location: Location,
) -> None:
    job = _job_at(pipeline_result, location, WorkMode.ONSITE)

    assert assess_location(job, candidate, rules).score == 30


def test_unknown_work_mode_in_accepted_city_uses_group_priority(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    assessment = assess_location(
        _job_at(pipeline_result, _FLORIPA, WorkMode.UNKNOWN), candidate, rules
    )

    assert assessment.score == 90
    assert "work mode was not informed" in assessment.reasons[0].explanation


def test_disabled_work_mode_is_penalized_without_review(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    no_onsite = _with_preferences(candidate, onsite_enabled=False)

    assessment = assess_location(
        _job_at(pipeline_result, _FLORIPA, WorkMode.ONSITE), no_onsite, rules
    )

    assert assessment.score == rules.work_modes.disabled_work_mode_location_score
    assert assessment.risks == ("Work mode outside preferences: onsite.",)
    assert assessment.review_reasons == ()


def test_remote_job_in_a_brazilian_region_counts_as_remote_brazil(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    job = _job_at(pipeline_result, Location(city="Florianopolis"), WorkMode.REMOTE)

    assert assess_location(job, candidate, rules).score == 100


def test_remote_job_without_country_requires_review(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    assessment = assess_location(
        _job_at(pipeline_result, Location(), WorkMode.REMOTE), candidate, rules
    )

    assert assessment.score == 45
    assert assessment.review_reasons


def test_unknown_location_remains_eligible(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    assessment = assess_location(
        _job_at(pipeline_result, Location(), WorkMode.UNKNOWN), candidate, rules
    )

    assert assessment.score == 30
    assert "not informed" in assessment.reasons[0].explanation

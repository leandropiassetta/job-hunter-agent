"""Location compatibility driven by each candidate's preferences."""

import pytest

from job_hunter.application.mock_pipeline import MockPipelineResult
from job_hunter.config.models import BusinessRules
from job_hunter.domain.enums import PriorityLevel, WorkMode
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
    [Location(region="Grande Florianópolis"), Location(city="Grande Florianópolis")],
)
def test_exact_regional_label_matches_an_accepted_group(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    location: Location,
) -> None:
    job = _job_at(pipeline_result, location, WorkMode.HYBRID)

    assessment = assess_location(job, candidate, rules)

    assert assessment.score == 90
    assert assessment.review_reasons == ()
    assert "Grande Florianópolis" in assessment.reasons[0].evidence


@pytest.mark.parametrize(
    "location",
    [
        Location(city="Sao Jose", state_code="PR", country_code="BR"),
        Location(city="Sao Jose", state_code="SC", country_code="US"),
        Location(region="Grande Florianópolis", state_code="PR"),
        Location(city="Cidade Exemplo", region="Grande Florianópolis"),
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


@pytest.mark.parametrize("requires_review", [True, False])
def test_disabled_work_mode_is_penalized_and_review_is_configurable(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    requires_review: bool,
) -> None:
    # ADR-0026 (F19A-002): the review reason replaced the former silent penalty.
    payload = rules.model_dump(mode="python")
    payload["work_modes"]["disabled_work_mode_requires_review"] = requires_review
    no_onsite = _with_preferences(candidate, onsite_enabled=False)

    assessment = assess_location(
        _job_at(pipeline_result, _FLORIPA, WorkMode.ONSITE),
        no_onsite,
        BusinessRules.model_validate(payload),
    )

    assert assessment.score == rules.work_modes.disabled_work_mode_location_score
    assert assessment.risks == ("Work mode outside preferences: onsite.",)
    assert bool(assessment.review_reasons) is requires_review


def test_remote_job_in_a_brazilian_region_counts_as_remote_brazil(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    job = _job_at(pipeline_result, Location(city="Florianopolis"), WorkMode.REMOTE)

    assert assess_location(job, candidate, rules).score == 100


@pytest.mark.parametrize("location", [Location(country_code="BR"), Location(city="Florianópolis")])
def test_remote_brazil_preference_applies_to_explicit_and_inferred_country(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    location: Location,
) -> None:
    job = _job_at(pipeline_result, location, WorkMode.REMOTE)
    opted_out = _with_preferences(candidate, remote_brazil=False)

    assessment = assess_location(job, opted_out, rules)

    assert assessment.score == rules.work_modes.disabled_work_mode_location_score
    assert assessment.risks
    assert assessment.review_reasons == ()
    assert "deprioritized" in assessment.reasons[0].explanation


def test_remote_brazil_uses_configured_priority(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
) -> None:
    job = _job_at(pipeline_result, Location(country_code="BR"), WorkMode.REMOTE)
    rules.work_modes.remote_brazil_priority = PriorityLevel.MEDIUM

    assert assess_location(job, candidate, rules).score == 70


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


@pytest.mark.parametrize("work_mode", [WorkMode.HYBRID, WorkMode.REMOTE])
def test_user_can_opt_out_of_review_for_unconfirmed_location(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    work_mode: WorkMode,
) -> None:
    job = _job_at(pipeline_result, Location(), work_mode)
    opted_out = _with_preferences(candidate, other_locations_require_review=False)

    assert assess_location(job, candidate, rules).review_reasons
    assert assess_location(job, opted_out, rules).review_reasons == ()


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

"""Domain validation tests."""

from datetime import datetime
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from job_hunter.application.mock_pipeline import MockPipelineResult
from job_hunter.config.loader import load_candidate_profile
from job_hunter.domain.enums import SalaryPeriod
from job_hunter.domain.models import SalaryExpectation, SalaryRange, SourceObservation


def test_example_candidate_profile_is_fictitious_and_valid() -> None:
    profile = load_candidate_profile(Path("config/candidate_profile.example.toml"))

    assert profile.data_classification == "fictional_example"
    assert profile.profile_id == "fictional-example"
    assert not profile.salary_expectation.configured


def test_salary_range_rejects_maximum_below_minimum() -> None:
    with pytest.raises(ValidationError, match="salary maximum"):
        SalaryRange(
            currency="BRL",
            period=SalaryPeriod.MONTHLY,
            minimum=Decimal("9000"),
            maximum=Decimal("8000"),
        )


def test_configured_salary_expectation_requires_a_range() -> None:
    with pytest.raises(ValidationError, match="requires at least one range"):
        SalaryExpectation(configured=True)


def test_source_observation_rejects_naive_datetime(
    pipeline_result: MockPipelineResult,
) -> None:
    observation = pipeline_result.batches[0].observations[0]
    payload = observation.model_dump(mode="python")
    payload["observed_at"] = datetime(2026, 7, 20, 12, 0)

    with pytest.raises(ValidationError, match="timezone"):
        SourceObservation.model_validate(payload)

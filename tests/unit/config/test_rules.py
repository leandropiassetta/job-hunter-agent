"""Business-rules schema tests."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from job_hunter.config.loader import load_business_rules
from job_hunter.config.models import BusinessRules


def test_business_rules_load_and_keep_non_eliminatory_defaults() -> None:
    rules = load_business_rules(Path("config/business_rules.example.toml"))

    assert not rules.eligibility.different_primary_stack_auto_exclude
    assert not rules.eligibility.different_job_language_auto_exclude
    assert not rules.eligibility.old_but_open_job_auto_exclude
    assert rules.work_modes.remote_brazil_enabled


def test_dimension_weights_must_sum_to_one_hundred() -> None:
    rules = load_business_rules(Path("config/business_rules.example.toml"))
    payload = rules.model_dump(mode="python")
    payload["scoring"]["dimension_weights"]["direct_fit"] = 41

    with pytest.raises(ValidationError, match="must sum to 100"):
        BusinessRules.model_validate(payload)


def test_freshness_bands_must_be_contiguous() -> None:
    rules = load_business_rules(Path("config/business_rules.example.toml"))
    payload = rules.model_dump(mode="python")
    payload["freshness_bands"][1]["minimum_days"] = 5

    with pytest.raises(ValidationError, match="contiguous"):
        BusinessRules.model_validate(payload)


def test_case_sensitive_aliases_must_reference_configured_technologies(
    rules: BusinessRules,
) -> None:
    payload = rules.model_dump(mode="python")
    payload["scoring"]["technology"]["case_sensitive_aliases"] = {"cobol": ["COBOL"]}

    with pytest.raises(ValidationError, match="configured technologies"):
        BusinessRules.model_validate(payload)

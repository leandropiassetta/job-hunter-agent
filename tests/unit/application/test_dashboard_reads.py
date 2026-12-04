"""Pure read-model rules of the 22C dashboard reads."""

from pathlib import Path

import pytest

from job_hunter.application.dashboard import (
    SourceErrorCategory,
    location_group_catalog,
    source_error_category,
)
from job_hunter.config.loader import load_business_rules

_KNOWN_CODES = {
    "network_error": SourceErrorCategory.NETWORK,
    "collection_deadline_exceeded": SourceErrorCategory.NETWORK,
    "http_status": SourceErrorCategory.HTTP_STATUS,
    "redirect_rejected": SourceErrorCategory.ACCESS_REJECTED,
    "unexpected_host": SourceErrorCategory.ACCESS_REJECTED,
    "source_not_approved": SourceErrorCategory.ACCESS_REJECTED,
    "invalid_json": SourceErrorCategory.INVALID_RESPONSE,
    "invalid_envelope": SourceErrorCategory.INVALID_RESPONSE,
    "invalid_content_length": SourceErrorCategory.INVALID_RESPONSE,
    "unexpected_content_type": SourceErrorCategory.INVALID_RESPONSE,
    "response_too_large": SourceErrorCategory.INVALID_RESPONSE,
    "job_limit_exceeded": SourceErrorCategory.INVALID_RESPONSE,
    "invalid_source_record": SourceErrorCategory.INVALID_RESPONSE,
    "partial_source_records": SourceErrorCategory.INVALID_RESPONSE,
    "unstable_pagination": SourceErrorCategory.INVALID_RESPONSE,
    "invalid_source_config": SourceErrorCategory.CONFIGURATION,
    "source_config_mismatch": SourceErrorCategory.CONFIGURATION,
    "duplicate_source_id": SourceErrorCategory.CONFIGURATION,
    "curated_sources_invalid": SourceErrorCategory.CONFIGURATION,
    "worker_internal_error": SourceErrorCategory.INTERNAL,
    "lease_expired": SourceErrorCategory.INTERNAL,
    "retryable_import_failure": SourceErrorCategory.INTERNAL,
    "catalog_absence_failed": SourceErrorCategory.INTERNAL,
}


@pytest.mark.parametrize(("code", "category"), sorted(_KNOWN_CODES.items()))
def test_known_internal_codes_map_to_their_public_category(
    code: str,
    category: SourceErrorCategory,
) -> None:
    assert source_error_category(code) is category


@pytest.mark.parametrize("code", ["new_connector_code", "", "NETWORK_ERROR", " network_error"])
def test_any_other_code_is_unknown(code: str) -> None:
    assert source_error_category(code) is SourceErrorCategory.UNKNOWN


def test_no_error_has_no_category() -> None:
    assert source_error_category(None) is None


def test_location_group_catalog_follows_the_policy_without_cities_or_priorities() -> None:
    rules = load_business_rules(Path("config/business_rules.example.toml"))

    catalog = location_group_catalog(rules)

    assert catalog.policy_id == rules.policy_id
    assert catalog.revision == rules.revision
    assert [item.id for item in catalog.items] == [group.id for group in rules.location_groups]
    assert [item.label for item in catalog.items] == [
        group.label for group in rules.location_groups
    ]
    assert set(catalog.items[0].model_dump()) == {"id", "label", "country_code", "state_code"}

"""Validation tests for the source registry."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from job_hunter.config.loader import load_source_registry
from job_hunter.config.source_models import SourceRegistryConfig
from job_hunter.domain.enums import SourceLifecycleStatus


def test_source_registry_loads_with_safe_discovery_defaults() -> None:
    config = load_source_registry(Path("config/sources.example.toml"))

    assert not config.discovery.enabled
    assert config.discovery.human_review_required
    assert not config.discovery.deduplicate_by_connector_type
    assert not config.proposal_lifecycle.auto_approve
    assert not config.proposal_lifecycle.auto_enable
    assert SourceLifecycleStatus.ACTIVE in config.proposal_lifecycle.allowed_states
    assert SourceLifecycleStatus.DEGRADED in config.proposal_lifecycle.allowed_states
    assert any(source.domains for source in config.sources)


def test_source_registry_rejects_automatic_enable() -> None:
    config = load_source_registry(Path("config/sources.example.toml"))
    payload = config.model_dump(mode="python")
    payload["proposal_lifecycle"]["auto_enable"] = True

    with pytest.raises(ValidationError, match="automatically approved or enabled"):
        SourceRegistryConfig.model_validate(payload)


def test_source_registry_rejects_duplicate_domain_ownership() -> None:
    config = load_source_registry(Path("config/sources.example.toml"))
    payload = config.model_dump(mode="python")
    payload["sources"][0]["domains"] = ["feed-known.example.test"]

    with pytest.raises(ValidationError, match="assigned to both"):
        SourceRegistryConfig.model_validate(payload)


def test_source_registry_rejects_connector_type_as_source_identity() -> None:
    config = load_source_registry(Path("config/sources.example.toml"))
    payload = config.model_dump(mode="python")
    payload["discovery"]["deduplicate_by_connector_type"] = True

    with pytest.raises(
        ValidationError,
        match="connector type cannot identify a unique source",
    ):
        SourceRegistryConfig.model_validate(payload)

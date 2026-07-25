"""Shared deterministic fixtures using only fictitious data."""

import asyncio
from datetime import UTC, datetime
from pathlib import Path

import pytest

from job_hunter.application.mock_pipeline import MockPipelineResult, run_mock_pipeline
from job_hunter.collectors.mock import build_fictitious_candidate, build_mock_collectors
from job_hunter.config.loader import load_business_rules, load_source_registry
from job_hunter.config.models import BusinessRules
from job_hunter.config.source_models import SourceRegistryConfig
from job_hunter.domain.models import CandidateProfileVersion


@pytest.fixture
def reference_time() -> datetime:
    return datetime(2026, 7, 20, 12, 0, tzinfo=UTC)


@pytest.fixture
def rules() -> BusinessRules:
    return load_business_rules(Path("config/business_rules.example.toml"))


@pytest.fixture
def source_registry_config() -> SourceRegistryConfig:
    return load_source_registry(Path("config/sources.example.toml"))


@pytest.fixture
def candidate() -> CandidateProfileVersion:
    return build_fictitious_candidate()


@pytest.fixture
def pipeline_result(
    reference_time: datetime,
    rules: BusinessRules,
    candidate: CandidateProfileVersion,
) -> MockPipelineResult:
    return asyncio.run(
        run_mock_pipeline(
            build_mock_collectors(reference_time),
            candidate,
            rules,
            reference_time=reference_time,
        )
    )

"""Shared deterministic fixtures using only fictitious data."""

import asyncio
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

import pytest

from job_hunter.application.mock_pipeline import MockPipelineResult, run_mock_pipeline
from job_hunter.collectors.mock import build_fictitious_candidate, build_mock_collectors
from job_hunter.config.loader import load_business_rules, load_source_registry
from job_hunter.config.models import BusinessRules
from job_hunter.config.source_models import SourceRegistryConfig
from job_hunter.domain.enums import EvidenceType, PriorityLevel, Seniority
from job_hunter.domain.models import CandidateProfileVersion, Location
from job_hunter.domain.profile import (
    PreferenceContent,
    ResumeContent,
    ResumeExperience,
    ResumeSkill,
    RoleTarget,
    YearMonth,
)


@pytest.fixture
def reference_time() -> datetime:
    return datetime(2026, 7, 20, 12, 0, tzinfo=UTC)


@pytest.fixture
def profile_user_id() -> UUID:
    return UUID("00000000-0000-4000-8000-000000000099")


@pytest.fixture
def resume_content() -> ResumeContent:
    return ResumeContent(
        candidate_name="Pessoa Ficticia",
        location=Location(country_code="BR", state_code="EX", city="Cidade Exemplo"),
        professional_summary="Resumo inteiramente ficticio.",
        experiences=(
            ResumeExperience(
                experience_id="fictional-experience",
                employer="Empresa Ficticia",
                role="Pessoa Desenvolvedora",
                started_at=YearMonth(year=2024, month=1),
                ended_at=YearMonth(year=2024, month=12),
                achievements=("Resultado ficticio",),
                skills=("Tecnologia Ficticia",),
            ),
        ),
        skills=(
            ResumeSkill(
                skill="Tecnologia Ficticia",
                evidence_type=EvidenceType.STUDY,
            ),
        ),
    )


@pytest.fixture
def preference_content() -> PreferenceContent:
    return PreferenceContent(
        accepted_location_group_ids=("example-region",),
        role_targets=(RoleTarget(role="Funcao Ficticia", priority=PriorityLevel.MEDIUM),),
        accepted_seniorities=(Seniority.JUNIOR, Seniority.MID),
    )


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

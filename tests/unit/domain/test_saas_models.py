"""Invariant tests for the shared catalog and tenant-owned SaaS models."""

from datetime import datetime
from uuid import uuid4

import pytest
from pydantic import AnyHttpUrl, ValidationError

from job_hunter.domain.applications import Application, ApplicationTransition
from job_hunter.domain.catalog import (
    CatalogScope,
    SourcePosting,
    SourcePostingContent,
    SourcePostingObservation,
    SourceSyncState,
)
from job_hunter.domain.enums import (
    ApplicationStatus,
    CatalogVisibility,
    JobAvailability,
    MatchAnalysisStatus,
    MatchRecommendation,
    SourceAccessMethod,
)
from job_hunter.domain.matching import UserJobMatch


def test_catalog_scope_requires_consistent_private_owner() -> None:
    with pytest.raises(ValidationError, match="private catalog scope requires an owner"):
        CatalogScope(visibility=CatalogVisibility.PRIVATE)

    with pytest.raises(ValidationError, match="shared catalog scope cannot have an owner"):
        CatalogScope(visibility=CatalogVisibility.SHARED, owner_user_id=uuid4())


def test_source_posting_rejects_observation_before_discovery(
    reference_time: datetime,
) -> None:
    earlier = reference_time.replace(year=reference_time.year - 1)

    with pytest.raises(ValidationError, match="cannot precede first discovery"):
        SourcePosting(
            scope=CatalogScope.shared(),
            source_id="public-source",
            original_id="job-101",
            original_url=AnyHttpUrl("https://jobs.example.test/101"),
            first_discovered_at=reference_time,
            last_observed_at=earlier,
            availability=JobAvailability.OPEN,
            current_observation_id=uuid4(),
        )


def test_source_observation_rejects_authentication_query_parameters(
    reference_time: datetime,
) -> None:
    with pytest.raises(ValidationError, match="authentication parameters"):
        SourcePostingObservation(
            source_posting_id=uuid4(),
            observed_at=reference_time,
            original_url=AnyHttpUrl("https://jobs.example.test/101?access_token=fictitious-secret"),
            source_reference="security-test",
            payload_sha256="a" * 64,
            ingestion_method=SourceAccessMethod.MANUAL_IMPORT,
            adapter_version="test-1",
            schema_version="1",
            content=SourcePostingContent(
                title="Vaga Ficticia",
                company="Empresa Ficticia",
                description="Descricao ficticia.",
            ),
        )


def test_source_sync_state_rejects_success_after_latest_attempt(
    reference_time: datetime,
) -> None:
    later = reference_time.replace(year=reference_time.year + 1)

    with pytest.raises(ValidationError, match="cannot be after the latest attempt"):
        SourceSyncState(
            source_id="public-source",
            last_attempt_at=reference_time,
            last_remote_success_at=later,
        )


def test_completed_match_requires_a_current_evaluation(
    reference_time: datetime,
) -> None:
    with pytest.raises(ValidationError, match="requires a current evaluation"):
        UserJobMatch(
            user_id=uuid4(),
            opportunity_id=uuid4(),
            opportunity_scope=CatalogScope.shared(),
            analysis_status=MatchAnalysisStatus.COMPLETED,
            recommendation=MatchRecommendation.RECOMMENDED,
            created_at=reference_time,
            updated_at=reference_time,
        )


def test_application_rejects_an_inconsistent_transition_chain(
    reference_time: datetime,
) -> None:
    application_id = uuid4()
    transitions = (
        ApplicationTransition(
            application_id=application_id,
            previous_status=None,
            new_status=ApplicationStatus.PLANNED,
            changed_at=reference_time,
            actor_component="application-orchestrator",
            reason="Fictitious opportunity was selected for manual review.",
        ),
        ApplicationTransition(
            application_id=application_id,
            previous_status=ApplicationStatus.APPROVED,
            new_status=ApplicationStatus.SUBMITTED,
            changed_at=reference_time,
            actor_component="application-agent",
            reason="Fictitious submission.",
        ),
    )

    with pytest.raises(ValidationError, match="chain is inconsistent"):
        Application(
            application_id=application_id,
            user_id=uuid4(),
            opportunity_id=uuid4(),
            status=ApplicationStatus.SUBMITTED,
            created_at=reference_time,
            updated_at=reference_time,
            transitions=transitions,
        )


def test_source_posting_content_normalizes_state_code() -> None:
    content = SourcePostingContent(
        title="Pessoa Desenvolvedora Ficticia",
        company="Empresa Ficticia",
        description="Descricao ficticia.",
        state_code=" sc ",
    )

    assert content.state_code == "SC"


def test_source_posting_content_rejects_long_state_code() -> None:
    with pytest.raises(ValidationError):
        SourcePostingContent(
            title="Pessoa Desenvolvedora Ficticia",
            company="Empresa Ficticia",
            description="Descricao ficticia.",
            state_code="ABCD",
        )

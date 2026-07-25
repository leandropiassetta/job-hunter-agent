"""Invariant tests for the shared catalog and tenant-owned SaaS models."""

from datetime import datetime
from uuid import uuid4

import pytest
from pydantic import AnyHttpUrl, ValidationError

from job_hunter.domain.applications import Application, ApplicationTransition
from job_hunter.domain.catalog import SourcePosting, SourceSyncState
from job_hunter.domain.enums import (
    ApplicationStatus,
    JobAvailability,
    MatchAnalysisStatus,
    MatchRecommendation,
)
from job_hunter.domain.matching import UserJobMatch


def test_source_posting_requires_current_observation_in_history(
    reference_time: datetime,
) -> None:
    with pytest.raises(ValidationError, match="current observation must belong"):
        SourcePosting(
            source_id="public-source",
            original_id="job-101",
            original_url=AnyHttpUrl("https://jobs.example.test/101"),
            first_discovered_at=reference_time,
            last_synchronized_at=reference_time,
            availability=JobAvailability.OPEN,
            current_observation_id=uuid4(),
            observation_ids=(uuid4(),),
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

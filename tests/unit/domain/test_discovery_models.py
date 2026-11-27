"""Validation tests for source-discovery domain models."""

from datetime import datetime

import pytest
from pydantic import AnyHttpUrl, ValidationError

from job_hunter.domain.discovery import (
    DiscoveryBatch,
    DiscoveryDecision,
    DiscoveryEvidence,
)
from job_hunter.domain.enums import ConfidenceLevel, DiscoveryDecisionType, DiscoveryEvidenceType


def test_discovery_evidence_rejects_credentials(reference_time: datetime) -> None:
    with pytest.raises(ValidationError, match="cannot contain credentials"):
        DiscoveryEvidence(
            strategy_id="mock-strategy",
            evidence_type=DiscoveryEvidenceType.MANUAL_SUGGESTION,
            source_name="Fonte Ficticia",
            homepage_url=AnyHttpUrl("https://user:secret@jobs.example.test"),
            evidence_url=AnyHttpUrl("https://evidence.example.test/item"),
            observed_at=reference_time,
        )


def test_discovery_batch_requires_matching_strategy_ids(
    reference_time: datetime,
) -> None:
    evidence = DiscoveryEvidence(
        strategy_id="other-strategy",
        evidence_type=DiscoveryEvidenceType.MANUAL_SUGGESTION,
        source_name="Fonte Ficticia",
        homepage_url=AnyHttpUrl("https://jobs.example.test"),
        evidence_url=AnyHttpUrl("https://evidence.example.test/item"),
        observed_at=reference_time,
    )

    with pytest.raises(ValidationError, match="must match"):
        DiscoveryBatch(
            strategy_id="mock-strategy",
            started_at=reference_time,
            completed_at=reference_time,
            evidence=[evidence],
        )


def test_discovery_evidence_deduplicates_capabilities(
    reference_time: datetime,
) -> None:
    evidence = DiscoveryEvidence(
        strategy_id="mock-strategy",
        evidence_type=DiscoveryEvidenceType.MANUAL_SUGGESTION,
        source_name="Fonte Ficticia",
        homepage_url=AnyHttpUrl("https://jobs.example.test"),
        evidence_url=AnyHttpUrl("https://evidence.example.test/item"),
        observed_at=reference_time,
        capabilities=["job_posting", "JOB_POSTING", " job_status "],
    )

    assert evidence.capabilities == ["job_posting", "job_status"]


def test_discovery_decision_requires_traceable_origin(
    reference_time: datetime,
) -> None:
    with pytest.raises(ValidationError, match="require a strategy or evidence origin"):
        DiscoveryDecision(
            decision_type=DiscoveryDecisionType.STRATEGY_FAILED,
            decided_at=reference_time,
            rule_id="source-discovery.test-v1",
            rule_revision=1,
            reason="Fictitious failure without an origin.",
            confidence=ConfidenceLevel.UNKNOWN,
        )

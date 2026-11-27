"""Behavior tests for deterministic source discovery."""

import asyncio
from datetime import datetime

from pydantic import AnyHttpUrl

from job_hunter.application.source_discovery import SourceDiscoveryService
from job_hunter.config.source_models import SourceRegistryConfig
from job_hunter.discovery.factory import known_sources_from_config
from job_hunter.discovery.mock import MockDiscoveryStrategy, build_mock_discovery_strategies
from job_hunter.discovery.repository import InMemorySourceDiscoveryStore
from job_hunter.domain.discovery import DiscoveryBatch, DiscoveryEvidence
from job_hunter.domain.enums import (
    ConfidenceLevel,
    DiscoveryDecisionType,
    DiscoveryEvidenceType,
    SourceAccessMethod,
    SourceLifecycleStatus,
)


class FailingDiscoveryStrategy:
    @property
    def strategy_id(self) -> str:
        return "known_ats_detection"

    async def discover(self) -> DiscoveryBatch:
        raise RuntimeError("fictitious strategy failure")


class UnconfiguredDiscoveryStrategy:
    @property
    def strategy_id(self) -> str:
        return "unconfigured_strategy"

    async def discover(self) -> DiscoveryBatch:
        raise AssertionError("an unconfigured strategy must not be invoked")


def test_discovery_consolidates_evidence_and_requires_review(
    reference_time: datetime,
    source_registry_config: SourceRegistryConfig,
) -> None:
    store = InMemorySourceDiscoveryStore(known_sources_from_config(source_registry_config))
    result = asyncio.run(
        SourceDiscoveryService(store, source_registry_config).run(
            build_mock_discovery_strategies(reference_time),
            reference_time=reference_time,
        )
    )

    assert len(result.candidates) == 2
    assert len(result.proposals) == 2
    assert all(decision.strategy_id for decision in result.decisions)
    talent = next(
        item for item in result.candidates if item.canonical_domain == "talent-grid.example.test"
    )
    assert len(talent.evidence_ids) == 2
    assert talent.confidence.level == ConfidenceLevel.HIGH
    talent_proposal = next(
        item for item in result.proposals if item.candidate_key == talent.candidate_key
    )
    assert talent_proposal.recommended_access_method == SourceAccessMethod.PUBLIC_PAGE
    assert talent_proposal.human_review_required
    assert not talent_proposal.automatically_approved
    assert not talent_proposal.automatically_enabled

    orbit_proposal = next(
        item for item in result.proposals if item.candidate_key == "domain:jobs-orbit.example.test"
    )
    assert orbit_proposal.recommended_connector_id == "generic-orbit-ats"
    assert any(
        decision.known_source_id == "official-company-careers-template"
        for decision in result.decisions
    )


def test_repeated_discovery_does_not_duplicate_evidence(
    reference_time: datetime,
    source_registry_config: SourceRegistryConfig,
) -> None:
    store = InMemorySourceDiscoveryStore(known_sources_from_config(source_registry_config))
    service = SourceDiscoveryService(store, source_registry_config)
    strategies = build_mock_discovery_strategies(reference_time)

    asyncio.run(service.run(strategies, reference_time=reference_time))
    repeated = asyncio.run(service.run(strategies, reference_time=reference_time))

    assert {len(item.evidence_ids) for item in repeated.candidates} == {1, 2}
    duplicate_decisions = [
        decision
        for decision in repeated.decisions
        if decision.decision_type == DiscoveryDecisionType.DUPLICATE_EVIDENCE
    ]
    assert len(duplicate_decisions) == 4
    assert all(decision.evidence_ids for decision in duplicate_decisions)


def test_strategy_failure_does_not_block_independent_strategy(
    reference_time: datetime,
    source_registry_config: SourceRegistryConfig,
) -> None:
    store = InMemorySourceDiscoveryStore(known_sources_from_config(source_registry_config))
    working_strategy = build_mock_discovery_strategies(reference_time)[0]

    result = asyncio.run(
        SourceDiscoveryService(store, source_registry_config).run(
            [FailingDiscoveryStrategy(), working_strategy],
            reference_time=reference_time,
        )
    )

    assert len(result.batches) == 2
    assert result.batches[0].errors
    assert result.candidates
    assert any(
        decision.decision_type == DiscoveryDecisionType.STRATEGY_FAILED
        for decision in result.decisions
    )


def test_additional_strategy_does_not_reduce_high_confidence(
    reference_time: datetime,
    source_registry_config: SourceRegistryConfig,
) -> None:
    homepage = AnyHttpUrl("https://stable-source.example.test/jobs")
    high_evidence = DiscoveryEvidence(
        strategy_id="known_ats_detection",
        evidence_type=DiscoveryEvidenceType.ATS_FINGERPRINT,
        source_name="Fonte Estavel Ficticia",
        homepage_url=homepage,
        evidence_url=AnyHttpUrl("https://evidence-a.example.test/source"),
        observed_at=reference_time,
        access_method_hint=SourceAccessMethod.GENERIC_CONNECTOR,
        confidence_level=ConfidenceLevel.HIGH,
    )
    low_evidence = DiscoveryEvidence(
        strategy_id="manual_suggestion",
        evidence_type=DiscoveryEvidenceType.MANUAL_SUGGESTION,
        source_name="Fonte Estavel Ficticia",
        homepage_url=homepage,
        evidence_url=AnyHttpUrl("https://evidence-b.example.test/source"),
        observed_at=reference_time,
        access_method_hint=SourceAccessMethod.MANUAL_IMPORT,
        confidence_level=ConfidenceLevel.LOW,
    )
    store = InMemorySourceDiscoveryStore(known_sources_from_config(source_registry_config))
    strategies = [
        MockDiscoveryStrategy("known_ats_detection", reference_time, [high_evidence]),
        MockDiscoveryStrategy("manual_suggestion", reference_time, [low_evidence]),
    ]

    result = asyncio.run(
        SourceDiscoveryService(store, source_registry_config).run(
            strategies, reference_time=reference_time
        )
    )

    assert result.candidates[0].confidence.level == ConfidenceLevel.HIGH
    assert len(result.candidates[0].evidence_ids) == 2


def test_unconfigured_strategy_is_rejected_without_execution(
    reference_time: datetime,
    source_registry_config: SourceRegistryConfig,
) -> None:
    store = InMemorySourceDiscoveryStore(known_sources_from_config(source_registry_config))

    result = asyncio.run(
        SourceDiscoveryService(store, source_registry_config).run(
            [UnconfiguredDiscoveryStrategy()],
            reference_time=reference_time,
        )
    )

    assert result.batches[0].errors[0].code == "discovery.strategy_not_configured"
    assert not result.candidates
    assert not result.proposals
    assert result.decisions[0].decision_type == DiscoveryDecisionType.STRATEGY_FAILED


def test_rejected_proposal_is_resuggested_only_with_new_evidence(
    reference_time: datetime,
    source_registry_config: SourceRegistryConfig,
) -> None:
    store = InMemorySourceDiscoveryStore(known_sources_from_config(source_registry_config))
    service = SourceDiscoveryService(store, source_registry_config)
    search_strategy, official_strategy = build_mock_discovery_strategies(reference_time)

    asyncio.run(service.run([search_strategy], reference_time=reference_time))
    candidate_key = "domain:talent-grid.example.test"
    proposal = store.get_proposal(candidate_key)
    assert proposal is not None
    store.save_proposal(proposal.model_copy(update={"status": SourceLifecycleStatus.REJECTED}))

    repeated_without_new_evidence = asyncio.run(
        service.run([search_strategy], reference_time=reference_time)
    )
    unchanged = next(
        item
        for item in repeated_without_new_evidence.proposals
        if item.candidate_key == candidate_key
    )
    assert unchanged.status == SourceLifecycleStatus.REJECTED

    with_new_evidence = asyncio.run(service.run([official_strategy], reference_time=reference_time))
    resuggested = next(
        item for item in with_new_evidence.proposals if item.candidate_key == candidate_key
    )
    assert resuggested.status == SourceLifecycleStatus.PROPOSED
    assert any(
        decision.decision_type == DiscoveryDecisionType.RESUGGESTED_WITH_NEW_EVIDENCE
        for decision in with_new_evidence.decisions
    )

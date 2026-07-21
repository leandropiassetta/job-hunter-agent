"""Provenance and conflict-preservation tests."""

from job_hunter.application.mock_pipeline import MockPipelineResult
from job_hunter.domain.enums import ContractType


def test_two_sources_are_consolidated_without_losing_observations(
    pipeline_result: MockPipelineResult,
) -> None:
    job = next(item for item in pipeline_result.jobs if item.group_key == "mock-aurora-go-backend")

    assert len(job.observations) == 2
    assert {item.source_id for item in job.observations} == {
        "mock-official-careers",
        "mock-public-feed",
    }
    assert {claim.source_id for claim in job.evidence_claims} == {
        "mock-official-careers",
        "mock-public-feed",
    }


def test_conflicting_contract_is_kept_and_higher_confidence_value_wins(
    pipeline_result: MockPipelineResult,
) -> None:
    job = next(item for item in pipeline_result.jobs if item.group_key == "mock-aurora-go-backend")
    fact = job.consolidated_facts["contract_type"]
    claim_by_id = {claim.claim_id: claim for claim in job.evidence_claims}

    assert job.contract_type is ContractType.FULL_TIME
    assert fact.value == ContractType.FULL_TIME.value
    assert len(fact.conflicting_claim_ids) == 1
    conflicting_claim = claim_by_id[fact.conflicting_claim_ids[0]]
    assert conflicting_claim.source_id == "mock-public-feed"
    assert conflicting_claim.original_value == ContractType.PJ.value


def test_every_consolidated_fact_points_to_existing_claims(
    pipeline_result: MockPipelineResult,
) -> None:
    for job in pipeline_result.jobs:
        claim_ids = {claim.claim_id for claim in job.evidence_claims}
        for fact in job.consolidated_facts.values():
            assert set(fact.supporting_claim_ids) <= claim_ids
            assert set(fact.conflicting_claim_ids) <= claim_ids

"""End-to-end in-memory pipeline backed only by fictitious collectors."""

import asyncio
from dataclasses import dataclass
from datetime import datetime

from job_hunter.application.consolidation import JobConsolidator
from job_hunter.collectors.base import Collector
from job_hunter.config.models import BusinessRules
from job_hunter.domain.models import (
    CandidateProfileVersion,
    CollectionBatch,
    JobPosting,
    SearchQuery,
)
from job_hunter.scoring.scorer import DeterministicScorer


@dataclass(frozen=True, slots=True)
class MockPipelineResult:
    batches: list[CollectionBatch]
    jobs: list[JobPosting]


async def run_mock_pipeline(
    collectors: list[Collector],
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    *,
    reference_time: datetime,
) -> MockPipelineResult:
    query = SearchQuery(
        keywords=["software engineer", "backend", "full stack", "frontend"],
        country_code="BR",
        include_remote=True,
    )
    batches = list(await asyncio.gather(*(collector.collect(query) for collector in collectors)))
    observations = [observation for batch in batches for observation in batch.observations]
    consolidated = JobConsolidator().consolidate(
        observations,
        consolidated_at=reference_time,
    )
    scorer = DeterministicScorer()
    evaluated = [
        scorer.evaluate_job(job, candidate, rules, evaluated_at=reference_time)
        for job in consolidated
    ]
    evaluated.sort(
        key=lambda item: item.score.priority_score if item.score is not None else -1,
        reverse=True,
    )
    return MockPipelineResult(batches=batches, jobs=evaluated)

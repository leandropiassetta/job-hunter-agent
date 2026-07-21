"""Contract tests shared by the fictitious collectors."""

import asyncio
from datetime import datetime

import pytest

from job_hunter.collectors.base import Collector
from job_hunter.collectors.mock import build_mock_collectors
from job_hunter.domain.models import SearchQuery


@pytest.mark.parametrize("collector_index", [0, 1])
def test_mock_collector_contract(collector_index: int, reference_time: datetime) -> None:
    collector = build_mock_collectors(reference_time)[collector_index]

    assert isinstance(collector, Collector)
    batch = asyncio.run(collector.collect(SearchQuery()))
    assert batch.source_id == collector.source_id
    assert batch.collected_at == reference_time
    assert batch.observations
    assert not batch.errors
    assert not batch.served_from_cache
    assert all(item.source_id == collector.source_id for item in batch.observations)

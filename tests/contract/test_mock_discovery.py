"""Contract tests for fictitious discovery strategies."""

import asyncio
from datetime import datetime

import pytest

from job_hunter.discovery.base import DiscoveryStrategy
from job_hunter.discovery.mock import build_mock_discovery_strategies


@pytest.mark.parametrize("strategy_index", [0, 1])
def test_mock_discovery_strategy_contract(
    strategy_index: int,
    reference_time: datetime,
) -> None:
    strategy = build_mock_discovery_strategies(reference_time)[strategy_index]

    assert isinstance(strategy, DiscoveryStrategy)
    batch = asyncio.run(strategy.discover())
    assert batch.strategy_id == strategy.strategy_id
    assert batch.started_at == reference_time
    assert batch.completed_at == reference_time
    assert batch.evidence
    assert not batch.errors
    assert all(evidence.strategy_id == strategy.strategy_id for evidence in batch.evidence)

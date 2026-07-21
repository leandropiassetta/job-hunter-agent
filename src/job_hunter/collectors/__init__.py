"""Collector contracts and deterministic mock adapters."""

from job_hunter.collectors.base import Collector
from job_hunter.collectors.mock import build_mock_collectors

__all__ = ["Collector", "build_mock_collectors"]

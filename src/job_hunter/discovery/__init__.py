"""Source-discovery ports and in-memory adapters."""

from job_hunter.discovery.base import DiscoveryStrategy, SourceDiscoveryStore
from job_hunter.discovery.repository import InMemorySourceDiscoveryStore

__all__ = [
    "DiscoveryStrategy",
    "InMemorySourceDiscoveryStore",
    "SourceDiscoveryStore",
]

"""Common contract implemented by every current and future collector."""

from typing import Protocol, runtime_checkable

from job_hunter.domain.models import CollectionBatch, SearchQuery


@runtime_checkable
class Collector(Protocol):
    @property
    def source_id(self) -> str: ...

    async def collect(self, query: SearchQuery) -> CollectionBatch: ...

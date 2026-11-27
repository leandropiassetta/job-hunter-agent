"""Ports for source-discovery strategies and storage."""

from typing import Protocol, runtime_checkable
from uuid import UUID

from job_hunter.domain.discovery import (
    ConnectorProposal,
    DiscoveryBatch,
    DiscoveryEvidence,
    KnownSource,
    SourceCandidate,
)


@runtime_checkable
class DiscoveryStrategy(Protocol):
    @property
    def strategy_id(self) -> str: ...

    async def discover(self) -> DiscoveryBatch: ...


class SourceDiscoveryStore(Protocol):
    def find_known_source(self, domain: str) -> KnownSource | None: ...

    def add_evidence(self, evidence: DiscoveryEvidence, fingerprint: str) -> tuple[bool, UUID]: ...

    def get_evidence(self, evidence_id: UUID) -> DiscoveryEvidence: ...

    def list_evidence(self) -> list[DiscoveryEvidence]: ...

    def get_candidate(self, candidate_key: str) -> SourceCandidate | None: ...

    def save_candidate(self, candidate: SourceCandidate) -> None: ...

    def get_proposal(self, candidate_key: str) -> ConnectorProposal | None: ...

    def save_proposal(self, proposal: ConnectorProposal) -> None: ...

    def list_candidates(self) -> list[SourceCandidate]: ...

    def list_proposals(self) -> list[ConnectorProposal]: ...

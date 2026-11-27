"""In-memory source-discovery store used before persistence is introduced."""

from uuid import UUID

from job_hunter.discovery.normalization import canonical_domain
from job_hunter.domain.discovery import (
    ConnectorProposal,
    DiscoveryEvidence,
    KnownSource,
    SourceCandidate,
)


class InMemorySourceDiscoveryStore:
    def __init__(self, known_sources: list[KnownSource] | None = None) -> None:
        self._known_sources: dict[str, KnownSource] = {}
        self._evidence_by_id: dict[UUID, DiscoveryEvidence] = {}
        self._evidence_fingerprints: dict[str, UUID] = {}
        self._candidates: dict[str, SourceCandidate] = {}
        self._proposals: dict[str, ConnectorProposal] = {}
        for source in known_sources or []:
            self.add_known_source(source)

    def add_known_source(self, source: KnownSource) -> None:
        for raw_domain in source.domains:
            domain = canonical_domain(f"https://{raw_domain}")
            owner = self._known_sources.get(domain)
            if owner is not None and owner.source_id != source.source_id:
                raise ValueError(f"domain {domain!r} belongs to more than one known source")
            self._known_sources[domain] = source

    def find_known_source(self, domain: str) -> KnownSource | None:
        return self._known_sources.get(domain.casefold())

    def add_evidence(self, evidence: DiscoveryEvidence, fingerprint: str) -> tuple[bool, UUID]:
        existing_id = self._evidence_fingerprints.get(fingerprint)
        if existing_id is not None:
            return False, existing_id
        if evidence.evidence_id in self._evidence_by_id:
            raise ValueError(f"evidence id {evidence.evidence_id} already exists")
        self._evidence_fingerprints[fingerprint] = evidence.evidence_id
        self._evidence_by_id[evidence.evidence_id] = evidence
        return True, evidence.evidence_id

    def get_evidence(self, evidence_id: UUID) -> DiscoveryEvidence:
        return self._evidence_by_id[evidence_id]

    def list_evidence(self) -> list[DiscoveryEvidence]:
        return sorted(self._evidence_by_id.values(), key=lambda item: str(item.evidence_id))

    def get_candidate(self, candidate_key: str) -> SourceCandidate | None:
        return self._candidates.get(candidate_key)

    def save_candidate(self, candidate: SourceCandidate) -> None:
        self._candidates[candidate.candidate_key] = candidate

    def get_proposal(self, candidate_key: str) -> ConnectorProposal | None:
        return self._proposals.get(candidate_key)

    def save_proposal(self, proposal: ConnectorProposal) -> None:
        self._proposals[proposal.candidate_key] = proposal

    def list_candidates(self) -> list[SourceCandidate]:
        return sorted(self._candidates.values(), key=lambda item: item.canonical_domain)

    def list_proposals(self) -> list[ConnectorProposal]:
        return sorted(self._proposals.values(), key=lambda item: item.candidate_key)

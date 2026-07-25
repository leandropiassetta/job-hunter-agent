"""Fictitious discovery strategies that never access the network."""

from datetime import datetime

from pydantic import AnyHttpUrl

from job_hunter.domain.discovery import DiscoveryBatch, DiscoveryEvidence
from job_hunter.domain.enums import (
    ConfidenceLevel,
    DiscoveryEvidenceType,
    SourceAccessMethod,
)


class MockDiscoveryStrategy:
    def __init__(
        self,
        strategy_id: str,
        reference_time: datetime,
        evidence: list[DiscoveryEvidence],
    ) -> None:
        self._strategy_id = strategy_id
        self._reference_time = reference_time
        self._evidence = evidence

    @property
    def strategy_id(self) -> str:
        return self._strategy_id

    async def discover(self) -> DiscoveryBatch:
        return DiscoveryBatch(
            strategy_id=self.strategy_id,
            started_at=self._reference_time,
            completed_at=self._reference_time,
            evidence=list(self._evidence),
        )


def build_mock_discovery_strategies(
    reference_time: datetime,
) -> list[MockDiscoveryStrategy]:
    search_strategy_id = "permitted_search_api"
    official_link_strategy_id = "official_company_links"
    search_evidence = [
        DiscoveryEvidence(
            strategy_id=search_strategy_id,
            evidence_type=DiscoveryEvidenceType.PERMITTED_SEARCH_RESULT,
            source_name="Talent Grid Ficticia",
            homepage_url=AnyHttpUrl("https://talent-grid.example.test/jobs"),
            evidence_url=AnyHttpUrl("https://search.example.test/results/talent-grid-job-platform"),
            observed_at=reference_time,
            access_method_hint=SourceAccessMethod.PERMITTED_SEARCH,
            content_fingerprint="mock-search-talent-grid-v1",
            capabilities=["job_discovery", "job_posting"],
            confidence_level=ConfidenceLevel.LOW,
            notes=["Search result suggests a public job platform."],
        ),
        DiscoveryEvidence(
            strategy_id=search_strategy_id,
            evidence_type=DiscoveryEvidenceType.PERMITTED_SEARCH_RESULT,
            source_name="Carreiras Conhecidas Ficticias",
            homepage_url=AnyHttpUrl("https://careers-known.example.test/jobs"),
            evidence_url=AnyHttpUrl("https://search.example.test/results/known-careers-platform"),
            observed_at=reference_time,
            access_method_hint=SourceAccessMethod.PERMITTED_SEARCH,
            content_fingerprint="mock-search-known-careers-v1",
            capabilities=["job_posting"],
            confidence_level=ConfidenceLevel.LOW,
            notes=["This domain is already present in the configured registry."],
        ),
    ]
    official_link_evidence = [
        DiscoveryEvidence(
            strategy_id=official_link_strategy_id,
            evidence_type=DiscoveryEvidenceType.OFFICIAL_COMPANY_LINK,
            source_name="Talent Grid Ficticia",
            homepage_url=AnyHttpUrl("https://talent-grid.example.test/jobs"),
            evidence_url=AnyHttpUrl("https://company.example.test/careers/talent-grid-reference"),
            observed_at=reference_time,
            access_method_hint=SourceAccessMethod.PUBLIC_PAGE,
            content_fingerprint="mock-official-link-talent-grid-v1",
            capabilities=["job_discovery", "job_posting", "job_status"],
            confidence_level=ConfidenceLevel.HIGH,
            notes=["Fictitious official company page links to the platform."],
        ),
        DiscoveryEvidence(
            strategy_id=official_link_strategy_id,
            evidence_type=DiscoveryEvidenceType.ATS_FINGERPRINT,
            source_name="Orbit ATS Ficticio",
            homepage_url=AnyHttpUrl("https://jobs-orbit.example.test/openings"),
            evidence_url=AnyHttpUrl("https://company.example.test/careers/orbit-ats-fingerprint"),
            observed_at=reference_time,
            access_method_hint=SourceAccessMethod.GENERIC_CONNECTOR,
            content_fingerprint="mock-orbit-ats-fingerprint-v1",
            connector_id_hint="generic-orbit-ats",
            capabilities=["job_posting", "job_status"],
            confidence_level=ConfidenceLevel.MEDIUM,
            notes=["Fictitious markup matches a reusable ATS contract."],
        ),
    ]
    return [
        MockDiscoveryStrategy(search_strategy_id, reference_time, search_evidence),
        MockDiscoveryStrategy(
            official_link_strategy_id,
            reference_time,
            official_link_evidence,
        ),
    ]

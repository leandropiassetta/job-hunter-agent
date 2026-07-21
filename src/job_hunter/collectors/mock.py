"""In-memory collectors with entirely fictitious jobs and companies."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

from pydantic import AnyHttpUrl

from job_hunter.collectors.base import Collector
from job_hunter.domain.enums import (
    ConfidenceLevel,
    ContractType,
    EvidenceType,
    PriorityLevel,
    SalaryPeriod,
    SalaryReferenceType,
    Seniority,
    ValueBasis,
    WorkMode,
)
from job_hunter.domain.models import (
    CandidatePreferences,
    CandidateProfileVersion,
    CollectionBatch,
    Location,
    RolePreference,
    SalaryExpectation,
    SalaryRange,
    SalaryReference,
    SearchQuery,
    SkillEvidence,
    SourceObservation,
)


class MockCollector:
    def __init__(
        self,
        source_id: str,
        reference_time: datetime,
        observations: list[SourceObservation],
    ) -> None:
        self._source_id = source_id
        self._reference_time = reference_time
        self._observations = observations

    @property
    def source_id(self) -> str:
        return self._source_id

    async def collect(self, query: SearchQuery) -> CollectionBatch:
        del query
        return CollectionBatch(
            source_id=self.source_id,
            collected_at=self._reference_time,
            observations=list(self._observations),
        )


def build_mock_collectors(reference_time: datetime) -> list[Collector]:
    official_source = [
        SourceObservation(
            job_group_key="mock-aurora-go-backend",
            source_id="mock-official-careers",
            source_name="Carreiras Oficiais Ficticias",
            original_id="AUR-101",
            original_url=AnyHttpUrl("https://careers.example.test/jobs/AUR-101"),
            source_published_at=reference_time - timedelta(days=2),
            observed_at=reference_time,
            last_verified_at=reference_time,
            title="Pessoa Engenheira de Software Backend Go",
            company="Aurora Sistemas Ficticia",
            location=Location(city="Sao Paulo", state_code="SP", country_code="BR"),
            work_mode=WorkMode.REMOTE,
            contract_type=ContractType.FULL_TIME,
            seniority=Seniority.SENIOR,
            description=(
                "Desenvolvimento backend em Go com APIs REST, microsservicos, mensageria, "
                "sistemas distribuidos e observabilidade. Trabalho remoto no Brasil."
            ),
            requirements=[
                "Go",
                "APIs REST",
                "Microsservicos",
                "PostgreSQL",
                "AWS",
                "Testes automatizados",
            ],
            technologies=["Go", "PostgreSQL", "AWS", "Docker", "Datadog"],
            primary_technology="Go",
            job_language="pt-BR",
            is_open=True,
            salary_references=[
                SalaryReference(
                    reference_type=SalaryReferenceType.JOB_ADVERTISED,
                    salary_range=SalaryRange(
                        currency="BRL",
                        period=SalaryPeriod.MONTHLY,
                        minimum=Decimal("12000"),
                        maximum=Decimal("14500"),
                        contract_type=ContractType.FULL_TIME,
                        value_basis=ValueBasis.GROSS,
                    ),
                    source_id="mock-official-careers",
                    source_url=AnyHttpUrl("https://careers.example.test/jobs/AUR-101"),
                    observed_at=reference_time,
                    role="Backend Engineer",
                    company="Aurora Sistemas Ficticia",
                    seniority=Seniority.SENIOR,
                )
            ],
            source_confidence=ConfidenceLevel.HIGH,
        ),
        SourceObservation(
            job_group_key="mock-nimbus-dotnet-backend",
            source_id="mock-official-careers",
            source_name="Carreiras Oficiais Ficticias",
            original_id="NIM-202",
            original_url=AnyHttpUrl("https://careers.example.test/jobs/NIM-202"),
            source_published_at=reference_time - timedelta(days=5),
            observed_at=reference_time,
            last_verified_at=reference_time,
            title="Backend Software Engineer .NET",
            company="Nimbus Pagamentos Ficticia",
            location=Location(city="Sao Paulo", state_code="SP", country_code="BR"),
            work_mode=WorkMode.REMOTE,
            contract_type=ContractType.CLT,
            seniority=Seniority.MID,
            description=(
                "Build backend services with C# and .NET using REST APIs, microservices, "
                "messaging, PostgreSQL, AWS, automated tests and observability."
            ),
            requirements=[
                "C#/.NET",
                "REST APIs",
                "Microservices",
                "PostgreSQL",
                "AWS",
                "Automated tests",
            ],
            technologies=["C#", ".NET", "PostgreSQL", "AWS", "Docker"],
            primary_technology="C#/.NET",
            job_language="en",
            is_open=True,
            source_confidence=ConfidenceLevel.HIGH,
        ),
        SourceObservation(
            job_group_key="mock-lumen-frontend",
            source_id="mock-official-careers",
            source_name="Carreiras Oficiais Ficticias",
            original_id="LUM-303",
            original_url=AnyHttpUrl("https://careers.example.test/jobs/LUM-303"),
            source_published_at=reference_time - timedelta(days=10),
            observed_at=reference_time,
            last_verified_at=reference_time,
            title="Desenvolvedor Frontend TypeScript",
            company="Lumen Produtos Digitais Ficticia",
            location=Location(city="Sao Jose", state_code="SC", country_code="BR"),
            work_mode=WorkMode.HYBRID,
            contract_type=ContractType.CLT,
            seniority=Seniority.MID,
            description=(
                "Desenvolvimento frontend com TypeScript, React, APIs REST, testes "
                "automatizados e observabilidade. Modelo hibrido em Sao Jose."
            ),
            requirements=["TypeScript", "React", "APIs REST", "Testes automatizados"],
            technologies=["TypeScript", "React", "JavaScript"],
            primary_technology="TypeScript",
            job_language="pt-BR",
            is_open=True,
            source_confidence=ConfidenceLevel.HIGH,
        ),
        SourceObservation(
            job_group_key="mock-orbita-ruby-backend",
            source_id="mock-official-careers",
            source_name="Carreiras Oficiais Ficticias",
            original_id="ORB-404",
            original_url=AnyHttpUrl("https://careers.example.test/jobs/ORB-404"),
            source_published_at=reference_time - timedelta(days=45),
            observed_at=reference_time,
            last_verified_at=reference_time,
            title="Ruby Backend Developer",
            company="Orbita Commerce Ficticia",
            location=Location(city="Curitiba", state_code="PR", country_code="BR"),
            work_mode=WorkMode.REMOTE,
            contract_type=ContractType.PJ,
            seniority=Seniority.SENIOR,
            description=(
                "Backend em Ruby on Rails com APIs, PostgreSQL, mensageria, Docker e "
                "monitoramento. A vaga continua aberta para trabalho remoto no Brasil."
            ),
            requirements=["Ruby", "APIs", "PostgreSQL", "Mensageria"],
            technologies=["Ruby", "Rails", "PostgreSQL", "Docker"],
            primary_technology="Ruby",
            job_language="pt-BR",
            is_open=True,
            source_confidence=ConfidenceLevel.HIGH,
        ),
        SourceObservation(
            job_group_key="mock-zenite-python-closed",
            source_id="mock-official-careers",
            source_name="Carreiras Oficiais Ficticias",
            original_id="ZEN-505",
            original_url=AnyHttpUrl("https://careers.example.test/jobs/ZEN-505"),
            source_published_at=reference_time - timedelta(days=1),
            observed_at=reference_time,
            last_verified_at=reference_time,
            title="Python Software Engineer",
            company="Zenite Dados Ficticia",
            location=Location(city="Florianopolis", state_code="SC", country_code="BR"),
            work_mode=WorkMode.HYBRID,
            contract_type=ContractType.CLT,
            seniority=Seniority.MID,
            description="Software engineering com Python, APIs, PostgreSQL e GCP.",
            requirements=["Python", "APIs", "PostgreSQL", "GCP"],
            technologies=["Python", "FastAPI", "PostgreSQL", "GCP"],
            primary_technology="Python",
            job_language="pt-BR",
            is_open=False,
            source_confidence=ConfidenceLevel.HIGH,
        ),
    ]

    public_feed = [
        SourceObservation(
            job_group_key="mock-aurora-go-backend",
            source_id="mock-public-feed",
            source_name="Feed Publico Ficticio",
            original_id="FEED-901",
            original_url=AnyHttpUrl("https://feed.example.test/jobs/FEED-901"),
            source_published_at=reference_time - timedelta(days=2),
            observed_at=reference_time,
            last_verified_at=reference_time,
            title="Pessoa Engenheira de Software Backend Go",
            company="Aurora Sistemas Ficticia",
            location=Location(city="Sao Paulo", state_code="SP", country_code="BR"),
            work_mode=WorkMode.REMOTE,
            contract_type=ContractType.PJ,
            seniority=Seniority.SENIOR,
            description=(
                "Backend Go remoto com APIs, microsservicos, filas, Kubernetes e observabilidade."
            ),
            requirements=["Go", "APIs", "Kubernetes", "Observabilidade"],
            technologies=["Go", "Kubernetes", "Redis"],
            primary_technology="Golang",
            job_language="pt",
            is_open=True,
            source_confidence=ConfidenceLevel.MEDIUM,
        ),
        SourceObservation(
            job_group_key="mock-nimbus-dotnet-backend",
            source_id="mock-public-feed",
            source_name="Feed Publico Ficticio",
            original_id="FEED-902",
            original_url=AnyHttpUrl("https://feed.example.test/jobs/FEED-902"),
            source_published_at=reference_time - timedelta(days=5),
            observed_at=reference_time,
            last_verified_at=reference_time,
            title="Backend Software Engineer .NET",
            company="Nimbus Pagamentos Ficticia",
            location=Location(city="Sao Paulo", state_code="SP", country_code="BR"),
            work_mode=WorkMode.REMOTE,
            contract_type=ContractType.CLT,
            seniority=Seniority.MID,
            description="Vaga remota em C# com APIs e sistemas distribuidos.",
            requirements=["C#", "APIs", "Sistemas distribuidos"],
            technologies=["C#", ".NET", "PostgreSQL"],
            primary_technology="C#",
            job_language="pt-BR",
            is_open=True,
            source_confidence=ConfidenceLevel.MEDIUM,
        ),
    ]
    return [
        MockCollector("mock-official-careers", reference_time, official_source),
        MockCollector("mock-public-feed", reference_time, public_feed),
    ]


def build_fictitious_candidate() -> CandidateProfileVersion:
    skills = [
        ("Go", True, EvidenceType.PROFESSIONAL),
        ("Python", True, EvidenceType.PROFESSIONAL),
        ("Java", True, EvidenceType.PROFESSIONAL),
        ("TypeScript", False, EvidenceType.EDUCATION),
        ("PostgreSQL", True, EvidenceType.PROFESSIONAL),
        ("APIs REST", True, EvidenceType.PROFESSIONAL),
        ("Microsservicos", True, EvidenceType.PROFESSIONAL),
        ("Mensageria", True, EvidenceType.PROFESSIONAL),
        ("Sistemas distribuidos", True, EvidenceType.PROFESSIONAL),
        ("AWS", True, EvidenceType.PROFESSIONAL),
        ("GCP", True, EvidenceType.PROFESSIONAL),
        ("Docker", True, EvidenceType.PROFESSIONAL),
        ("Kubernetes", True, EvidenceType.PROFESSIONAL),
        ("Testes automatizados", True, EvidenceType.PROFESSIONAL),
        ("Observabilidade", True, EvidenceType.PROFESSIONAL),
    ]
    return CandidateProfileVersion(
        schema_version=1,
        profile_id="fictional-demo-candidate",
        profile_version=1,
        data_classification="fictional_example",
        display_name="Pessoa Candidata Ficticia",
        location=Location(city="Florianopolis", state_code="SC", country_code="BR"),
        preferences=CandidatePreferences(
            remote_brazil=True,
            accepted_location_group_ids=["greater-florianopolis"],
            other_locations_require_review=True,
            preferred_job_languages=["pt-BR", "pt"],
            other_job_languages_auto_exclude=False,
        ),
        language_proficiency={"english": "unknown"},
        salary_expectation=SalaryExpectation(configured=False),
        skill_evidence=[
            SkillEvidence(
                skill=name,
                evidence_type=evidence_type,
                professionally_validated=professional,
            )
            for name, professional, evidence_type in skills
        ],
        role_preference=[
            RolePreference(role="Backend Engineer", priority=PriorityLevel.VERY_HIGH),
            RolePreference(role="Software Engineer", priority=PriorityLevel.VERY_HIGH),
            RolePreference(role="Full Stack Engineer", priority=PriorityLevel.HIGH),
            RolePreference(role="Frontend Engineer", priority=PriorityLevel.MEDIUM),
        ],
    )

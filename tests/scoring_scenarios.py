"""Fictitious scoring scenarios recreated from the 19A functional validation.

The 19A records (docs/work/2026-11-30-matching-functional-validation.md) list
the twelve scenarios, but their inputs were generated outside the repository
and were not kept; these builders recreate them from that description with
fictitious data only, so absolute scores differ from the 19A table.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from job_hunter.domain.enums import (
    ContractType,
    EvidenceType,
    PriorityLevel,
    Seniority,
    WorkMode,
)
from job_hunter.domain.models import (
    CandidatePreferences,
    CandidateProfileVersion,
    JobPosting,
    Location,
    RolePreference,
    SkillEvidence,
    SourceObservation,
    TechnologyPreference,
)

REFERENCE_TIME = datetime(2026, 7, 20, 12, 0, tzinfo=UTC)
_BACKEND = "Backend Engineer"
_BASE_DESCRIPTION = (
    "Build and operate APIs, microservices and relational databases for a fictitious product."
)


def candidate_19a(skills: list[SkillEvidence] | None = None) -> CandidateProfileVersion:
    """Backend profile: Python and PostgreSQL professional, Kotlin only studied."""

    return CandidateProfileVersion(
        schema_version=1,
        profile_id="fictitious-19a",
        profile_version=1,
        data_classification="fictitious",
        display_name="Pessoa Ficticia",
        location=Location(country_code="BR", state_code="SP", city="Sao Paulo"),
        evidence_text=(
            "Backend engineer building REST APIs, microservices, PostgreSQL databases, "
            "automated tests and cloud deployments for fictitious products."
        ),
        preferences=CandidatePreferences(
            remote_brazil=True,
            hybrid_enabled=True,
            onsite_enabled=False,
            accepted_seniorities=[Seniority.MID, Seniority.SENIOR],
            technology_targets=[
                TechnologyPreference(technology="Python", priority=PriorityLevel.HIGH)
            ],
            accepted_location_group_ids=["greater-sao-paulo"],
        ),
        language_proficiency={},
        skill_evidence=skills
        if skills is not None
        else [
            SkillEvidence(
                skill="Python",
                evidence_type=EvidenceType.PROFESSIONAL,
                professionally_validated=True,
            ),
            SkillEvidence(
                skill="PostgreSQL",
                evidence_type=EvidenceType.PROFESSIONAL,
                professionally_validated=True,
            ),
            SkillEvidence(skill="Kotlin", evidence_type=EvidenceType.STUDY),
        ],
        role_preference=[RolePreference(role=_BACKEND, priority=PriorityLevel.HIGH)],
    )


def build_job(
    key: str,
    *,
    title: str = _BACKEND,
    description: str = _BASE_DESCRIPTION,
    requirements: list[str] | None = None,
    location: Location | None = None,
    work_mode: WorkMode = WorkMode.REMOTE,
    seniority: Seniority = Seniority.SENIOR,
    job_language: str | None = "pt-BR",
    is_open: bool | None = True,
) -> JobPosting:
    observed = REFERENCE_TIME - timedelta(days=2)
    place = location or Location(country_code="BR")
    observation = SourceObservation(
        job_group_key=key,
        source_id="fictitious-source",
        source_name="fictitious-source",
        source_published_at=observed,
        observed_at=observed,
        last_verified_at=observed,
        title=title,
        company="Empresa Ficticia",
        location=place,
        work_mode=work_mode,
        contract_type=ContractType.CLT,
        seniority=seniority,
        description=description,
        requirements=requirements or [],
        job_language=job_language,
        is_open=is_open,
    )
    return JobPosting(
        group_key=key,
        observations=[observation],
        title=title,
        company="Empresa Ficticia",
        location=place,
        work_mode=work_mode,
        contract_type=ContractType.CLT,
        seniority=seniority,
        description=description,
        requirements=requirements or [],
        job_language=job_language,
        is_open=is_open,
        published_at=observed,
        first_collected_at=observed,
        last_verified_at=observed,
    )


def scenarios_19a() -> dict[str, JobPosting]:
    python_requirements = ["Python", "PostgreSQL", "REST APIs", "Microservices"]
    return {
        "s01": build_job("s01", requirements=python_requirements),
        "s02": build_job(
            "s02",
            title="Backend Engineer (Go)",
            requirements=["Go", "REST APIs", "Microservices", "Relational databases"],
        ),
        "s03": build_job(
            "s03",
            title="Sales Executive",
            description="Prospect fictitious customers and close sales contracts.",
            requirements=["Negotiation", "CRM"],
        ),
        "s04": build_job(
            "s04",
            requirements=[
                *python_requirements,
                "Nice to have: Kotlin, Scala",
                "Advanced English is a plus",
            ],
        ),
        "s05": build_job(
            "s05",
            description=f"{_BASE_DESCRIPTION} No experience with Java or Ruby is required.",
            requirements=python_requirements,
        ),
        "s06": build_job(
            "s06",
            description=f"{_BASE_DESCRIPTION} Scala, required.",
            requirements=python_requirements,
        ),
        "s07": build_job(
            "s07",
            requirements=[*python_requirements, "Advanced English"],
            job_language="en",
        ),
        "s08": build_job(
            "s08",
            requirements=python_requirements,
            location=Location(country_code="BR", state_code="SP", city="Sao Paulo"),
            work_mode=WorkMode.HYBRID,
        ),
        "s09": build_job(
            "s09",
            requirements=python_requirements,
            location=Location(country_code="BR", state_code="PE", city="Recife"),
            work_mode=WorkMode.ONSITE,
        ),
        "s10": build_job(
            "s10",
            requirements=python_requirements,
            location=Location(country_code="US"),
            job_language="en",
        ),
        "s11": build_job("s11", requirements=python_requirements, seniority=Seniority.JUNIOR),
        "s12": build_job("s12", requirements=python_requirements, is_open=False),
    }

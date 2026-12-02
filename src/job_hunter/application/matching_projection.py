"""Rebuild scorer inputs from canonical Profile and Catalog records."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from enum import StrEnum
from typing import Any

from job_hunter.domain.catalog import (
    Opportunity,
    SourcePosting,
    SourcePostingContent,
    SourcePostingObservation,
)
from job_hunter.domain.enums import (
    ConfidenceLevel,
    ContractType,
    EvidenceType,
    JobAvailability,
    JobStatus,
    Seniority,
    WorkMode,
)
from job_hunter.domain.models import (
    CandidatePreferences,
    CandidateProfileVersion,
    JobPosting,
    Location,
    RolePreference,
    SalaryReference,
    SkillEvidence,
    SourceObservation,
    TechnologyPreference,
)
from job_hunter.domain.profile import ProfileSnapshot
from job_hunter.scoring.normalization import normalize_text


def project_candidate_profile(snapshot: ProfileSnapshot) -> CandidateProfileVersion:
    """Create a disposable scorer projection from exact active Profile versions."""

    languages = {
        _language_key(item.language): item.proficiency for item in snapshot.resume.content.languages
    }
    skill_evidence = [
        SkillEvidence(
            skill=item.skill,
            evidence_type=item.evidence_type,
            professionally_validated=item.professionally_validated,
            years_of_experience=item.years_of_experience,
        )
        for item in snapshot.resume.content.skills
    ]
    # ADR-0026 (F20D-001): an experience is professional evidence even when the
    # same skill is also listed with another type; nothing is dropped.
    professional_skills = {
        item.skill.casefold() for item in skill_evidence if item.professionally_validated
    }
    for experience in snapshot.resume.content.experiences:
        for skill in experience.skills:
            if skill.casefold() not in professional_skills:
                skill_evidence.append(
                    SkillEvidence(
                        skill=skill,
                        evidence_type=EvidenceType.PROFESSIONAL,
                        professionally_validated=True,
                    )
                )
                professional_skills.add(skill.casefold())
    preferences = snapshot.preferences.content
    return CandidateProfileVersion(
        schema_version=1,
        profile_id=str(snapshot.user.user_id),
        profile_version=max(1, snapshot.user.revision),
        data_classification="private",
        display_name=snapshot.resume.content.candidate_name,
        location=snapshot.resume.content.location,
        evidence_text=_resume_evidence_text(snapshot),
        preferences=CandidatePreferences(
            remote_brazil=preferences.remote_brazil,
            hybrid_enabled=preferences.hybrid_enabled,
            onsite_enabled=preferences.onsite_enabled,
            accepted_seniorities=list(preferences.accepted_seniorities),
            accepted_contract_types=list(preferences.accepted_contract_types),
            technology_targets=[
                TechnologyPreference(technology=item.technology, priority=item.priority)
                for item in preferences.technology_targets
            ],
            accepted_location_group_ids=list(preferences.accepted_location_group_ids),
            other_locations_require_review=preferences.other_locations_require_review,
            preferred_job_languages=list(preferences.preferred_job_languages),
            other_job_languages_auto_exclude=preferences.other_job_languages_auto_exclude,
        ),
        language_proficiency=languages,
        salary_expectation=preferences.salary_expectation,
        skill_evidence=skill_evidence,
        role_preference=[
            RolePreference(role=item.role, priority=item.priority)
            for item in preferences.role_targets
        ],
    )


def project_job_posting(
    opportunity: Opportunity,
    postings: Sequence[SourcePosting],
    observations: Sequence[SourcePostingObservation],
) -> JobPosting:
    """Create a scorer projection while preserving every current source observation."""

    posting_by_id = {item.source_posting_id: item for item in postings}
    observation_by_posting = {item.source_posting_id: item for item in observations}
    expected_posting_ids = set(opportunity.source_posting_ids)
    if set(posting_by_id) != expected_posting_ids:
        raise ValueError("matching projection requires every opportunity source posting")
    if set(observation_by_posting) != expected_posting_ids:
        raise ValueError("matching projection requires one current observation per source posting")

    for posting_id in expected_posting_ids:
        posting = posting_by_id[posting_id]
        observation = observation_by_posting[posting_id]
        if posting.scope != opportunity.scope:
            raise ValueError("matching projection cannot cross catalog scopes")
        if posting.current_observation_id != observation.observation_id:
            raise ValueError("matching projection requires each posting's current observation")

    ordered_pairs = sorted(
        (
            (posting_by_id[posting_id], observation_by_posting[posting_id])
            for posting_id in expected_posting_ids
        ),
        key=lambda pair: (
            pair[1].observed_at,
            str(pair[1].observation_id),
        ),
    )
    primary_posting, primary_observation = ordered_pairs[-1]
    content = primary_observation.content
    newest_first = [observation.content for _, observation in reversed(ordered_pairs)]
    source_observations = [
        _project_source_observation(opportunity, posting, observation)
        for posting, observation in ordered_pairs
    ]
    availability_values = {posting.availability for posting, _ in ordered_pairs}
    is_open = _project_availability(primary_posting.availability)
    conflicting_availability = len(availability_values) > 1
    fields = {name: _consolidate_field(newest_first, name) for name in _CONSOLIDATED_FIELDS}
    conflicts = sorted(name for name, (_, conflict) in fields.items() if conflict)
    published = [
        observation.source_published_at
        for _, observation in ordered_pairs
        if observation.source_published_at is not None
    ]

    def value(name: str) -> Any:
        return fields[name][0]

    return JobPosting(
        job_id=opportunity.opportunity_id,
        group_key=str(opportunity.opportunity_id),
        observations=source_observations,
        title=content.title,
        company=content.company,
        location=Location(
            country_code=value("country_code"),
            city=value("city"),
            state_code=value("state_code"),
            region=value("region"),
        ),
        work_mode=value("work_mode") or WorkMode.UNKNOWN,
        contract_type=value("contract_type") or ContractType.UNKNOWN,
        seniority=value("seniority") or Seniority.UNKNOWN,
        description=content.description,
        requirements=_union_text(item.requirements for item in newest_first),
        technologies=[],
        primary_technology=None,
        job_language=value("job_language"),
        is_open=is_open,
        relocation_required=None,
        salary_references=_union(item.salary_references for item in newest_first),
        published_at=min(published, default=None),
        first_collected_at=min(item.first_discovered_at for item, _ in ordered_pairs),
        last_verified_at=max(item.last_observed_at for item, _ in ordered_pairs),
        status=JobStatus.NEW,
        possible_duplicate=len(ordered_pairs) > 1,
        human_review_required=(
            opportunity.human_review_required or conflicting_availability or bool(conflicts)
        ),
        consolidation_conflicts=conflicts,
    )


# ADR-0026, decision 3: structured fields consolidated across every posting.
_CONSOLIDATED_FIELDS = (
    "country_code",
    "state_code",
    "city",
    "region",
    "work_mode",
    "contract_type",
    "seniority",
    "job_language",
)


def _consolidate_field(
    newest_first: Sequence[SourcePostingContent], name: str
) -> tuple[object | None, bool]:
    """Return the single known value of a field, or unknown with a conflict flag.

    A value counts as known when it is a non-empty text or an enumeration other
    than ``unknown``. Texts are compared after ``normalize_text``; the value used
    is the one written by the most recent observation that informs the field.
    """

    known: list[object] = []
    keys: set[object] = set()
    for content in newest_first:
        raw = getattr(content, name)
        if isinstance(raw, StrEnum):
            if raw.value == "unknown":
                continue
            key: object = raw
        elif isinstance(raw, str) and (key := normalize_text(raw)):
            pass
        else:
            continue
        known.append(raw)
        keys.add(key)
    if len(keys) == 1:
        return known[0], False
    return None, len(keys) > 1


def _union_text(groups: Iterable[Sequence[str]]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for group in groups:
        for item in group:
            if item.casefold() not in seen:
                seen.add(item.casefold())
                result.append(item)
    return result


def _union(groups: Iterable[Sequence[SalaryReference]]) -> list[SalaryReference]:
    result: list[SalaryReference] = []
    for group in groups:
        result.extend(item for item in group if item not in result)
    return result


def _project_source_observation(
    opportunity: Opportunity,
    posting: SourcePosting,
    observation: SourcePostingObservation,
) -> SourceObservation:
    content = observation.content
    return SourceObservation(
        observation_id=observation.observation_id,
        job_group_key=str(opportunity.opportunity_id),
        source_id=posting.source_id,
        source_name=posting.source_id,
        original_id=posting.original_id,
        original_url=observation.original_url,
        source_published_at=observation.source_published_at,
        observed_at=observation.observed_at,
        last_verified_at=posting.last_observed_at,
        connector_version=observation.adapter_version,
        schema_version=observation.schema_version,
        title=content.title,
        company=content.company,
        location=Location(
            country_code=content.country_code,
            city=content.city or None,
            state_code=content.state_code,
            region=content.region,
        ),
        work_mode=content.work_mode,
        contract_type=content.contract_type,
        seniority=content.seniority,
        description=content.description,
        requirements=list(content.requirements),
        technologies=[],
        primary_technology=None,
        job_language=content.job_language,
        is_open=_project_availability(posting.availability),
        relocation_required=None,
        salary_references=list(content.salary_references),
        source_confidence=ConfidenceLevel.UNKNOWN,
    )


def _project_availability(availability: JobAvailability) -> bool | None:
    if availability is JobAvailability.OPEN:
        return True
    if availability in {JobAvailability.CLOSED, JobAvailability.UNAVAILABLE}:
        return False
    return None


def _language_key(language: str) -> str:
    normalized = normalize_text(language)
    if normalized in {"english", "ingles"}:
        return "english"
    return normalized


def _resume_evidence_text(snapshot: ProfileSnapshot) -> str | None:
    resume = snapshot.resume.content
    parts = [resume.normalized_text or "", resume.professional_summary or ""]
    for experience in resume.experiences:
        parts.extend(
            [
                experience.role,
                experience.summary or "",
                *experience.achievements,
                *experience.skills,
            ]
        )
    value = " ".join(part.strip() for part in parts if part.strip())
    return value or None

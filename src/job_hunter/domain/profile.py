"""Versioned private profile domain models."""

from __future__ import annotations

from typing import Self
from uuid import UUID, uuid4

from pydantic import AwareDatetime, ConfigDict, Field, field_validator, model_validator

from job_hunter.domain.enums import (
    ContractType,
    EvidenceType,
    PriorityLevel,
    ProfileSourceKind,
    Seniority,
)
from job_hunter.domain.models import (
    DomainModel,
    Location,
    NonEmptyString,
    SalaryExpectation,
)


class ImmutableProfileModel(DomainModel):
    model_config = ConfigDict(frozen=True)


class YearMonth(ImmutableProfileModel):
    year: int = Field(ge=1900, le=2200)
    month: int | None = Field(default=None, ge=1, le=12)

    def is_definitely_before(self, other: YearMonth) -> bool:
        if self.year != other.year:
            return self.year < other.year
        if self.month is None or other.month is None:
            return False
        return self.month < other.month


class ProfileSource(ImmutableProfileModel):
    kind: ProfileSourceKind
    reference: NonEmptyString
    content_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    artifact_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")


class ResumeExperience(ImmutableProfileModel):
    experience_id: NonEmptyString
    employer: NonEmptyString
    role: NonEmptyString
    started_at: YearMonth
    ended_at: YearMonth | None = None
    current: bool = False
    summary: str | None = None
    achievements: tuple[NonEmptyString, ...] = ()
    skills: tuple[NonEmptyString, ...] = ()

    @field_validator("achievements", "skills")
    @classmethod
    def unique_values(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        normalized = tuple(value.strip() for value in values if value.strip())
        folded = [value.casefold() for value in normalized]
        if len(folded) != len(set(folded)):
            raise ValueError("resume experience values must be unique")
        return normalized

    @model_validator(mode="after")
    def valid_period(self) -> Self:
        if self.current and self.ended_at is not None:
            raise ValueError("current experience cannot have an end month")
        if self.ended_at is not None and self.ended_at.is_definitely_before(self.started_at):
            raise ValueError("experience end month cannot precede start month")
        return self


class ResumeEducation(ImmutableProfileModel):
    education_id: NonEmptyString
    institution: NonEmptyString
    program: NonEmptyString
    started_at: YearMonth | None = None
    ended_at: YearMonth | None = None
    completed: bool | None = None

    @model_validator(mode="after")
    def valid_period(self) -> Self:
        if (
            self.started_at is not None
            and self.ended_at is not None
            and self.ended_at.is_definitely_before(self.started_at)
        ):
            raise ValueError("education end month cannot precede start month")
        return self


class ResumeSkill(ImmutableProfileModel):
    skill: NonEmptyString
    evidence_type: EvidenceType
    professionally_validated: bool = False
    years_of_experience: float | None = Field(default=None, ge=0)


class LanguageCapability(ImmutableProfileModel):
    language: NonEmptyString
    proficiency: NonEmptyString
    validated: bool = False


class ResumeContent(ImmutableProfileModel):
    candidate_name: NonEmptyString
    location: Location
    normalized_text: NonEmptyString | None = None
    professional_summary: str | None = None
    experiences: tuple[ResumeExperience, ...] = ()
    education: tuple[ResumeEducation, ...] = ()
    skills: tuple[ResumeSkill, ...] = ()
    languages: tuple[LanguageCapability, ...] = ()

    @model_validator(mode="after")
    def unique_records(self) -> Self:
        collections = (
            ("experience", [item.experience_id for item in self.experiences]),
            ("education", [item.education_id for item in self.education]),
            ("skill", [item.skill.casefold() for item in self.skills]),
            ("language", [item.language.casefold() for item in self.languages]),
        )
        for label, identifiers in collections:
            if len(identifiers) != len(set(identifiers)):
                raise ValueError(f"resume {label} entries must be unique")
        return self


class RoleTarget(ImmutableProfileModel):
    role: NonEmptyString
    priority: PriorityLevel = PriorityLevel.MEDIUM


class TechnologyTarget(ImmutableProfileModel):
    technology: NonEmptyString
    priority: PriorityLevel = PriorityLevel.MEDIUM


class PreferenceCriterion(ImmutableProfileModel):
    criterion_id: NonEmptyString
    description: NonEmptyString


class PreferenceContent(ImmutableProfileModel):
    remote_brazil: bool = True
    hybrid_enabled: bool = True
    onsite_enabled: bool = True
    accepted_location_group_ids: tuple[NonEmptyString, ...] = ()
    other_locations_require_review: bool = True
    preferred_job_languages: tuple[NonEmptyString, ...] = ("pt-BR",)
    other_job_languages_auto_exclude: bool = False
    role_targets: tuple[RoleTarget, ...] = ()
    technology_targets: tuple[TechnologyTarget, ...] = ()
    required_criteria: tuple[PreferenceCriterion, ...] = ()
    preferred_criteria: tuple[PreferenceCriterion, ...] = ()
    exclusion_criteria: tuple[PreferenceCriterion, ...] = ()
    accepted_seniorities: tuple[Seniority, ...] = ()
    accepted_contract_types: tuple[ContractType, ...] = ()
    salary_expectation: SalaryExpectation = Field(default_factory=SalaryExpectation)

    @model_validator(mode="after")
    def unique_preferences(self) -> Self:
        collections: tuple[tuple[str, list[str]], ...] = (
            ("location group", list(self.accepted_location_group_ids)),
            (
                "job language",
                [item.casefold() for item in self.preferred_job_languages],
            ),
            ("role target", [item.role.casefold() for item in self.role_targets]),
            (
                "technology target",
                [item.technology.casefold() for item in self.technology_targets],
            ),
            ("seniority", [item.value for item in self.accepted_seniorities]),
            ("contract type", [item.value for item in self.accepted_contract_types]),
        )
        for label, values in collections:
            if len(values) != len(set(values)):
                raise ValueError(f"preference {label} entries must be unique")
        criterion_ids = [
            item.criterion_id
            for item in (self.required_criteria + self.preferred_criteria + self.exclusion_criteria)
        ]
        if len(criterion_ids) != len(set(criterion_ids)):
            raise ValueError("preference criterion ids must be unique across categories")
        return self


class User(DomainModel):
    user_id: UUID = Field(default_factory=uuid4)
    display_name: NonEmptyString
    created_at: AwareDatetime
    updated_at: AwareDatetime
    revision: int = Field(default=0, ge=0)
    active_resume_version_id: UUID | None = None
    active_preference_version_id: UUID | None = None

    @model_validator(mode="after")
    def valid_timestamps(self) -> Self:
        if self.updated_at < self.created_at:
            raise ValueError("user update cannot precede creation")
        return self

    def activate_versions(
        self,
        *,
        updated_at: AwareDatetime,
        resume_version_id: UUID | None = None,
        preference_version_id: UUID | None = None,
    ) -> User:
        payload = self.model_dump(mode="python")
        payload.update(
            {
                "updated_at": updated_at,
                "revision": self.revision + 1,
                "active_resume_version_id": (
                    resume_version_id
                    if resume_version_id is not None
                    else self.active_resume_version_id
                ),
                "active_preference_version_id": (
                    preference_version_id
                    if preference_version_id is not None
                    else self.active_preference_version_id
                ),
            }
        )
        return User.model_validate(payload)


class ResumeVersion(ImmutableProfileModel):
    resume_version_id: UUID = Field(default_factory=uuid4)
    user_id: UUID
    version_number: int = Field(ge=1)
    schema_version: int = Field(default=1, ge=1)
    created_at: AwareDatetime
    created_by: NonEmptyString
    source: ProfileSource
    content: ResumeContent


class PreferenceVersion(ImmutableProfileModel):
    preference_version_id: UUID = Field(default_factory=uuid4)
    user_id: UUID
    version_number: int = Field(ge=1)
    schema_version: int = Field(default=1, ge=1)
    created_at: AwareDatetime
    created_by: NonEmptyString
    source: ProfileSource
    content: PreferenceContent


class ProfileSnapshot(ImmutableProfileModel):
    user: User
    resume: ResumeVersion
    preferences: PreferenceVersion

    @model_validator(mode="after")
    def consistent_ownership_and_selection(self) -> Self:
        if self.resume.user_id != self.user.user_id:
            raise ValueError("resume version belongs to another user")
        if self.preferences.user_id != self.user.user_id:
            raise ValueError("preference version belongs to another user")
        if self.user.active_resume_version_id != self.resume.resume_version_id:
            raise ValueError("resume version is not active for the user")
        if self.user.active_preference_version_id != self.preferences.preference_version_id:
            raise ValueError("preference version is not active for the user")
        return self

"""Versioned profile domain tests."""

from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID

import pytest
from pydantic import ValidationError

from job_hunter.domain.enums import ProfileSourceKind
from job_hunter.domain.profile import (
    PreferenceContent,
    PreferenceCriterion,
    PreferenceVersion,
    ProfileSnapshot,
    ProfileSource,
    ResumeContent,
    ResumeExperience,
    ResumeVersion,
    User,
    YearMonth,
)


def _source(digest: str = "a" * 64) -> ProfileSource:
    return ProfileSource(
        kind=ProfileSourceKind.LOCAL_FILE,
        reference="profile.toml",
        content_sha256=digest,
    )


def test_experience_rejects_inconsistent_month_range() -> None:
    with pytest.raises(ValidationError, match="end month cannot precede"):
        ResumeExperience(
            experience_id="fictional",
            employer="Empresa Ficticia",
            role="Funcao Ficticia",
            started_at=YearMonth(year=2025, month=2),
            ended_at=YearMonth(year=2025, month=1),
        )

    with pytest.raises(ValidationError, match="current experience"):
        ResumeExperience(
            experience_id="fictional",
            employer="Empresa Ficticia",
            role="Funcao Ficticia",
            started_at=YearMonth(year=2025, month=1),
            ended_at=YearMonth(year=2025, month=2),
            current=True,
        )


def test_experience_accepts_year_only_without_inventing_month() -> None:
    experience = ResumeExperience(
        experience_id="fictional",
        employer="Empresa Ficticia",
        role="Funcao Ficticia",
        started_at=YearMonth(year=2024),
        ended_at=YearMonth(year=2025),
    )

    assert experience.started_at.month is None


def test_resume_rejects_duplicate_semantic_entries(
    resume_content: ResumeContent,
) -> None:
    experience = resume_content.experiences[0]
    with pytest.raises(ValidationError, match="experience entries must be unique"):
        ResumeContent(
            candidate_name=resume_content.candidate_name,
            location=resume_content.location,
            experiences=(experience, experience),
        )


def test_profile_versions_are_frozen(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
) -> None:
    version = ResumeVersion(
        user_id=profile_user_id,
        version_number=1,
        created_at=reference_time,
        created_by="test",
        source=_source(),
        content=resume_content,
    )

    with pytest.raises(ValidationError, match="frozen"):
        mutable_version = cast(Any, version)
        mutable_version.version_number = 2


def test_snapshot_requires_active_versions_owned_by_user(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
    preference_content: PreferenceContent,
) -> None:
    resume = ResumeVersion(
        user_id=profile_user_id,
        version_number=1,
        created_at=reference_time,
        created_by="test",
        source=_source(),
        content=resume_content,
    )
    preferences = PreferenceVersion(
        user_id=profile_user_id,
        version_number=1,
        created_at=reference_time,
        created_by="test",
        source=_source("b" * 64),
        content=preference_content,
    )
    user = User(
        user_id=profile_user_id,
        display_name=resume_content.candidate_name,
        created_at=reference_time,
        updated_at=reference_time,
        active_resume_version_id=resume.resume_version_id,
        active_preference_version_id=preferences.preference_version_id,
    )

    snapshot = ProfileSnapshot(user=user, resume=resume, preferences=preferences)

    assert snapshot.resume.resume_version_id == user.active_resume_version_id


def test_user_rejects_update_before_creation() -> None:
    with pytest.raises(ValidationError, match="cannot precede creation"):
        User(
            display_name="Pessoa Ficticia",
            created_at=datetime(2026, 7, 20, 12, tzinfo=UTC),
            updated_at=datetime(2026, 7, 20, 11, tzinfo=UTC),
        )

    with pytest.raises(ValidationError):
        User(
            display_name=" ",
            created_at=datetime(2026, 7, 20, 12, tzinfo=UTC),
            updated_at=datetime(2026, 7, 20, 12, tzinfo=UTC),
        )


def test_preferences_reject_duplicate_criterion_across_categories() -> None:
    criterion = PreferenceCriterion(
        criterion_id="fictional-criterion",
        description="Criterio inteiramente ficticio",
    )

    with pytest.raises(ValidationError, match="criterion ids must be unique"):
        PreferenceContent(
            required_criteria=(criterion,),
            preferred_criteria=(criterion,),
        )

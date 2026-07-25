"""Use cases for importing and reading versioned private profiles."""

from __future__ import annotations

from uuid import UUID

from pydantic import AwareDatetime, ConfigDict

from job_hunter.application.profile_repository import ProfileRepository
from job_hunter.domain.models import DomainModel, NonEmptyString
from job_hunter.domain.profile import (
    PreferenceContent,
    PreferenceVersion,
    ProfileSnapshot,
    ProfileSource,
    ResumeContent,
    ResumeVersion,
    User,
)


class ProfileNotFoundError(LookupError):
    """Raised when a requested private profile does not exist."""


class IncompleteProfileError(ValueError):
    """Raised when a user has no active resume or preferences."""


class ProfileImportConflictError(ValueError):
    """Raised when profile provenance conflicts with imported content."""


class ImportProfileCommand(DomainModel):
    model_config = ConfigDict(frozen=True)

    user_id: UUID
    recorded_at: AwareDatetime
    actor: NonEmptyString
    resume_source: ProfileSource
    resume: ResumeContent
    preference_source: ProfileSource
    preferences: PreferenceContent


class ImportProfileResult(DomainModel):
    model_config = ConfigDict(frozen=True)

    user: User
    resume_version: ResumeVersion
    preference_version: PreferenceVersion
    resume_created: bool
    preference_created: bool


def _next_version_number(
    versions: list[ResumeVersion] | list[PreferenceVersion],
) -> int:
    if not versions:
        return 1
    return max(item.version_number for item in versions) + 1


def _same_resume_import(
    current: ResumeVersion | None,
    source: ProfileSource,
    content: ResumeContent,
) -> bool:
    if current is None:
        return False
    if current.source.content_sha256 != source.content_sha256:
        return False
    if current.content != content:
        raise ProfileImportConflictError(
            "the same profile content hash cannot identify different structured data"
        )
    return True


def _same_preference_import(
    current: PreferenceVersion | None,
    source: ProfileSource,
    content: PreferenceContent,
) -> bool:
    if current is None:
        return False
    if current.source.content_sha256 != source.content_sha256:
        return False
    if current.content != content:
        raise ProfileImportConflictError(
            "the same profile content hash cannot identify different structured data"
        )
    return True


class ProfileService:
    def __init__(self, repository: ProfileRepository) -> None:
        self._repository = repository

    def import_profile(self, command: ImportProfileCommand) -> ImportProfileResult:
        user_id = command.user_id
        user = self._repository.get_user(user_id)
        if user is None:
            user = User(
                user_id=user_id,
                display_name=command.resume.display_name,
                created_at=command.recorded_at,
                updated_at=command.recorded_at,
            )
            self._repository.save_user(user)
        elif command.recorded_at < user.updated_at:
            raise ProfileImportConflictError(
                "profile import cannot precede the latest user revision"
            )

        current_resume = self._active_resume(user)
        current_preferences = self._active_preferences(user)
        resume_created = not _same_resume_import(
            current_resume,
            command.resume_source,
            command.resume,
        )
        preference_created = not _same_preference_import(
            current_preferences,
            command.preference_source,
            command.preferences,
        )

        resume_version = current_resume
        if resume_created:
            resume_versions = self._repository.list_resume_versions(user.user_id)
            resume_version = ResumeVersion(
                user_id=user.user_id,
                version_number=_next_version_number(resume_versions),
                created_at=command.recorded_at,
                created_by=command.actor,
                source=command.resume_source,
                content=command.resume,
            )
            self._repository.save_resume_version(resume_version)

        preference_version = current_preferences
        if preference_created:
            preference_versions = self._repository.list_preference_versions(user.user_id)
            preference_version = PreferenceVersion(
                user_id=user.user_id,
                version_number=_next_version_number(preference_versions),
                created_at=command.recorded_at,
                created_by=command.actor,
                source=command.preference_source,
                content=command.preferences,
            )
            self._repository.save_preference_version(preference_version)

        if resume_version is None or preference_version is None:
            raise IncompleteProfileError("profile import did not produce complete active versions")

        if resume_created or preference_created or user.display_name != command.resume.display_name:
            user = user.activate_versions(
                updated_at=command.recorded_at,
                display_name=command.resume.display_name,
                resume_version_id=resume_version.resume_version_id,
                preference_version_id=preference_version.preference_version_id,
            )
            self._repository.save_user(user)

        return ImportProfileResult(
            user=user,
            resume_version=resume_version,
            preference_version=preference_version,
            resume_created=resume_created,
            preference_created=preference_created,
        )

    def get_active_profile(self, user_id: UUID) -> ProfileSnapshot:
        user = self._repository.get_user(user_id)
        if user is None:
            raise ProfileNotFoundError("user profile was not found")

        resume = self._active_resume(user)
        preferences = self._active_preferences(user)
        if resume is None or preferences is None:
            raise IncompleteProfileError("user profile has no complete active snapshot")
        return ProfileSnapshot(user=user, resume=resume, preferences=preferences)

    def _active_resume(self, user: User) -> ResumeVersion | None:
        if user.active_resume_version_id is None:
            return None
        return self._repository.get_resume_version(
            user.user_id,
            user.active_resume_version_id,
        )

    def _active_preferences(self, user: User) -> PreferenceVersion | None:
        if user.active_preference_version_id is None:
            return None
        return self._repository.get_preference_version(
            user.user_id,
            user.active_preference_version_id,
        )

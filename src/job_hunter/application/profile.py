"""Use cases for creating and reading versioned private profiles."""

from __future__ import annotations

from uuid import UUID

from pydantic import AwareDatetime, ConfigDict

from job_hunter.application.profile_errors import (
    IncompleteProfileError,
    ProfileConcurrencyError,
    ProfileDuplicateError,
    ProfileImportConflictError,
    ProfileNotFoundError,
)
from job_hunter.application.profile_repository import ProfileRepository
from job_hunter.application.profile_uow import ProfileUnitOfWorkFactory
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


class ImmutableCommand(DomainModel):
    model_config = ConfigDict(frozen=True)


class CreateUserCommand(ImmutableCommand):
    user_id: UUID
    display_name: NonEmptyString
    recorded_at: AwareDatetime


class AddResumeVersionCommand(ImmutableCommand):
    user_id: UUID
    recorded_at: AwareDatetime
    actor: NonEmptyString
    source: ProfileSource
    content: ResumeContent


class AddPreferenceVersionCommand(ImmutableCommand):
    user_id: UUID
    recorded_at: AwareDatetime
    actor: NonEmptyString
    source: ProfileSource
    content: PreferenceContent


class ImportProfileCommand(ImmutableCommand):
    user_id: UUID
    user_display_name: NonEmptyString
    recorded_at: AwareDatetime
    actor: NonEmptyString
    resume_source: ProfileSource
    resume: ResumeContent
    preference_source: ProfileSource
    preferences: PreferenceContent


class ResumeVersionWriteResult(ImmutableCommand):
    version: ResumeVersion
    created: bool


class PreferenceVersionWriteResult(ImmutableCommand):
    version: PreferenceVersion
    created: bool


class ImportProfileResult(ImmutableCommand):
    user: User
    resume_version: ResumeVersion
    preference_version: PreferenceVersion
    resume_created: bool
    preference_created: bool


def _next_resume_version_number(versions: list[ResumeVersion]) -> int:
    if not versions:
        return 1
    return max(item.version_number for item in versions) + 1


def _next_preference_version_number(versions: list[PreferenceVersion]) -> int:
    if not versions:
        return 1
    return max(item.version_number for item in versions) + 1


def _validate_resume_hashes(
    versions: list[ResumeVersion],
    command: AddResumeVersionCommand,
) -> None:
    for version in versions:
        if version.source.content_sha256 == command.source.content_sha256:
            if version.content == command.content:
                continue
            raise ProfileImportConflictError(
                "the same resume content hash cannot identify different structured data"
            )


def _same_resume_import(
    current: ResumeVersion,
    command: AddResumeVersionCommand,
) -> bool:
    return (
        current.content == command.content
        and current.source == command.source
        and current.created_by == command.actor
    )


def _validate_preference_hashes(
    versions: list[PreferenceVersion],
    command: AddPreferenceVersionCommand,
) -> None:
    for version in versions:
        if version.source.content_sha256 == command.source.content_sha256:
            if version.content == command.content:
                continue
            raise ProfileImportConflictError(
                "the same preference content hash cannot identify different structured data"
            )


def _same_preference_import(
    current: PreferenceVersion,
    command: AddPreferenceVersionCommand,
) -> bool:
    return (
        current.content == command.content
        and current.source == command.source
        and current.created_by == command.actor
    )


class _ProfileOperations:
    def __init__(self, repository: ProfileRepository) -> None:
        self._repository = repository

    def create_user(self, command: CreateUserCommand) -> User:
        if self._repository.get_user(command.user_id) is not None:
            raise ProfileDuplicateError("user identifier already exists")
        user = User(
            user_id=command.user_id,
            display_name=command.display_name,
            created_at=command.recorded_at,
            updated_at=command.recorded_at,
        )
        self._repository.save_user(user)
        return user

    def get_user(self, user_id: UUID) -> User:
        user = self._repository.get_user(user_id)
        if user is None:
            raise ProfileNotFoundError("user was not found")
        return user

    def add_resume_version(
        self,
        command: AddResumeVersionCommand,
    ) -> ResumeVersionWriteResult:
        user = self.get_user(command.user_id)
        self._validate_recorded_at(user, command.recorded_at)
        versions = self._repository.list_resume_versions(user.user_id)
        _validate_resume_hashes(versions, command)
        current = self._active_resume(user)
        if current is not None and _same_resume_import(current, command):
            return ResumeVersionWriteResult(version=current, created=False)

        version = ResumeVersion(
            user_id=user.user_id,
            version_number=_next_resume_version_number(versions),
            created_at=command.recorded_at,
            created_by=command.actor,
            source=command.source,
            content=command.content,
        )
        self._repository.save_resume_version(version)
        updated_user = user.activate_versions(
            updated_at=command.recorded_at,
            resume_version_id=version.resume_version_id,
        )
        self._repository.save_user(updated_user)
        return ResumeVersionWriteResult(version=version, created=True)

    def get_current_resume(self, user_id: UUID) -> ResumeVersion:
        user = self.get_user(user_id)
        version = self._active_resume(user)
        if version is None:
            raise ProfileNotFoundError("user has no active resume version")
        return version

    def list_resume_versions(self, user_id: UUID) -> list[ResumeVersion]:
        self.get_user(user_id)
        return self._repository.list_resume_versions(user_id)

    def add_preference_version(
        self,
        command: AddPreferenceVersionCommand,
    ) -> PreferenceVersionWriteResult:
        user = self.get_user(command.user_id)
        self._validate_recorded_at(user, command.recorded_at)
        versions = self._repository.list_preference_versions(user.user_id)
        _validate_preference_hashes(versions, command)
        current = self._active_preferences(user)
        if current is not None and _same_preference_import(current, command):
            return PreferenceVersionWriteResult(version=current, created=False)

        version = PreferenceVersion(
            user_id=user.user_id,
            version_number=_next_preference_version_number(versions),
            created_at=command.recorded_at,
            created_by=command.actor,
            source=command.source,
            content=command.content,
        )
        self._repository.save_preference_version(version)
        updated_user = user.activate_versions(
            updated_at=command.recorded_at,
            preference_version_id=version.preference_version_id,
        )
        self._repository.save_user(updated_user)
        return PreferenceVersionWriteResult(version=version, created=True)

    def get_current_preferences(self, user_id: UUID) -> PreferenceVersion:
        user = self.get_user(user_id)
        version = self._active_preferences(user)
        if version is None:
            raise ProfileNotFoundError("user has no active preference version")
        return version

    def list_preference_versions(self, user_id: UUID) -> list[PreferenceVersion]:
        self.get_user(user_id)
        return self._repository.list_preference_versions(user_id)

    def import_profile(self, command: ImportProfileCommand) -> ImportProfileResult:
        user = self._repository.get_user(command.user_id)
        if user is None:
            user = self.create_user(
                CreateUserCommand(
                    user_id=command.user_id,
                    display_name=command.user_display_name,
                    recorded_at=command.recorded_at,
                )
            )
        elif user.display_name != command.user_display_name:
            raise ProfileImportConflictError("profile import cannot change the user display name")

        resume_result = self.add_resume_version(
            AddResumeVersionCommand(
                user_id=user.user_id,
                recorded_at=command.recorded_at,
                actor=command.actor,
                source=command.resume_source,
                content=command.resume,
            )
        )
        preference_result = self.add_preference_version(
            AddPreferenceVersionCommand(
                user_id=user.user_id,
                recorded_at=command.recorded_at,
                actor=command.actor,
                source=command.preference_source,
                content=command.preferences,
            )
        )
        current_user = self.get_user(user.user_id)
        return ImportProfileResult(
            user=current_user,
            resume_version=resume_result.version,
            preference_version=preference_result.version,
            resume_created=resume_result.created,
            preference_created=preference_result.created,
        )

    def get_active_profile(self, user_id: UUID) -> ProfileSnapshot:
        user = self.get_user(user_id)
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

    @staticmethod
    def _validate_recorded_at(user: User, recorded_at: AwareDatetime) -> None:
        if recorded_at < user.updated_at:
            raise ProfileConcurrencyError(
                "profile changes cannot be recorded before the current user revision"
            )


class ProfileService:
    """Execute every Profile operation inside an explicit Unit of Work."""

    def __init__(self, unit_of_work_factory: ProfileUnitOfWorkFactory) -> None:
        self._unit_of_work_factory = unit_of_work_factory

    def create_user(self, command: CreateUserCommand) -> User:
        with self._unit_of_work_factory() as unit_of_work:
            result = _ProfileOperations(unit_of_work.profiles).create_user(command)
            unit_of_work.commit()
            return result

    def get_user(self, user_id: UUID) -> User:
        with self._unit_of_work_factory() as unit_of_work:
            return _ProfileOperations(unit_of_work.profiles).get_user(user_id)

    def add_resume_version(
        self,
        command: AddResumeVersionCommand,
    ) -> ResumeVersionWriteResult:
        with self._unit_of_work_factory() as unit_of_work:
            unit_of_work.profiles.get_user_for_update(command.user_id)
            result = _ProfileOperations(unit_of_work.profiles).add_resume_version(command)
            unit_of_work.commit()
            return result

    def get_current_resume(self, user_id: UUID) -> ResumeVersion:
        with self._unit_of_work_factory() as unit_of_work:
            return _ProfileOperations(unit_of_work.profiles).get_current_resume(user_id)

    def list_resume_versions(self, user_id: UUID) -> list[ResumeVersion]:
        with self._unit_of_work_factory() as unit_of_work:
            return _ProfileOperations(unit_of_work.profiles).list_resume_versions(user_id)

    def add_preference_version(
        self,
        command: AddPreferenceVersionCommand,
    ) -> PreferenceVersionWriteResult:
        with self._unit_of_work_factory() as unit_of_work:
            unit_of_work.profiles.get_user_for_update(command.user_id)
            result = _ProfileOperations(unit_of_work.profiles).add_preference_version(command)
            unit_of_work.commit()
            return result

    def get_current_preferences(self, user_id: UUID) -> PreferenceVersion:
        with self._unit_of_work_factory() as unit_of_work:
            return _ProfileOperations(unit_of_work.profiles).get_current_preferences(user_id)

    def list_preference_versions(self, user_id: UUID) -> list[PreferenceVersion]:
        with self._unit_of_work_factory() as unit_of_work:
            return _ProfileOperations(unit_of_work.profiles).list_preference_versions(user_id)

    def import_profile(self, command: ImportProfileCommand) -> ImportProfileResult:
        with self._unit_of_work_factory() as unit_of_work:
            unit_of_work.profiles.get_user_for_update(command.user_id)
            result = _ProfileOperations(unit_of_work.profiles).import_profile(command)
            unit_of_work.commit()
            return result

    def get_active_profile(self, user_id: UUID) -> ProfileSnapshot:
        with self._unit_of_work_factory() as unit_of_work:
            return _ProfileOperations(unit_of_work.profiles).get_active_profile(user_id)

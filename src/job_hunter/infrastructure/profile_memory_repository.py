"""In-memory adapter for private versioned profiles."""

from __future__ import annotations

from copy import deepcopy
from uuid import UUID

from job_hunter.application.profile_errors import (
    ProfileConcurrencyError,
    ProfileConflictError,
    ProfileDuplicateError,
    ProfileReferenceError,
)
from job_hunter.domain.models import DomainModel
from job_hunter.domain.profile import PreferenceVersion, ResumeVersion, User


def _copy[ModelT: DomainModel](model: ModelT) -> ModelT:
    return model.model_copy(deep=True)


class InMemoryProfileRepository:
    def __init__(self) -> None:
        self._users: dict[UUID, User] = {}
        self._resume_versions: dict[UUID, ResumeVersion] = {}
        self._resume_ids_by_number: dict[tuple[UUID, int], UUID] = {}
        self._preference_versions: dict[UUID, PreferenceVersion] = {}
        self._preference_ids_by_number: dict[tuple[UUID, int], UUID] = {}

    def save_user(self, user: User) -> None:
        existing = self._users.get(user.user_id)
        if existing is None:
            if user.revision != 0:
                raise ProfileConcurrencyError("a new user must begin at revision zero")
        elif existing != user:
            if user.created_at != existing.created_at:
                raise ProfileConflictError("user creation time cannot be changed")
            if user.revision != existing.revision + 1:
                raise ProfileConcurrencyError("user revision must advance exactly once")
            if user.updated_at < existing.updated_at:
                raise ProfileConcurrencyError("user update time cannot move backwards")

        self._validate_active_references(user)
        self._users[user.user_id] = _copy(user)

    def get_user(self, user_id: UUID) -> User | None:
        user = self._users.get(user_id)
        return _copy(user) if user is not None else None

    def get_user_for_share(self, user_id: UUID) -> User | None:
        return self.get_user(user_id)

    def get_user_for_update(self, user_id: UUID) -> User | None:
        return self.get_user(user_id)

    def save_resume_version(self, version: ResumeVersion) -> None:
        user = self._require_user(version.user_id)
        if version.created_at < user.created_at:
            raise ProfileConflictError("resume version cannot precede user creation")
        if version.resume_version_id in self._resume_versions:
            raise ProfileDuplicateError("resume version identifier already exists")

        number_key = (version.user_id, version.version_number)
        if number_key in self._resume_ids_by_number:
            raise ProfileDuplicateError("resume version number already exists for this user")
        expected_number = (
            max(
                (
                    item.version_number
                    for item in self._resume_versions.values()
                    if item.user_id == version.user_id
                ),
                default=0,
            )
            + 1
        )
        if version.version_number != expected_number:
            raise ProfileConcurrencyError("resume versions must be sequential")

        self._resume_versions[version.resume_version_id] = _copy(version)
        self._resume_ids_by_number[number_key] = version.resume_version_id

    def get_resume_version(
        self,
        user_id: UUID,
        resume_version_id: UUID,
    ) -> ResumeVersion | None:
        version = self._resume_versions.get(resume_version_id)
        if version is None or version.user_id != user_id:
            return None
        return _copy(version)

    def list_resume_versions(self, user_id: UUID) -> list[ResumeVersion]:
        versions = [
            version for version in self._resume_versions.values() if version.user_id == user_id
        ]
        return [_copy(item) for item in sorted(versions, key=lambda item: item.version_number)]

    def save_preference_version(self, version: PreferenceVersion) -> None:
        user = self._require_user(version.user_id)
        if version.created_at < user.created_at:
            raise ProfileConflictError("preference version cannot precede user creation")
        if version.preference_version_id in self._preference_versions:
            raise ProfileDuplicateError("preference version identifier already exists")

        number_key = (version.user_id, version.version_number)
        if number_key in self._preference_ids_by_number:
            raise ProfileDuplicateError("preference version number already exists for this user")
        expected_number = (
            max(
                (
                    item.version_number
                    for item in self._preference_versions.values()
                    if item.user_id == version.user_id
                ),
                default=0,
            )
            + 1
        )
        if version.version_number != expected_number:
            raise ProfileConcurrencyError("preference versions must be sequential")

        self._preference_versions[version.preference_version_id] = _copy(version)
        self._preference_ids_by_number[number_key] = version.preference_version_id

    def get_preference_version(
        self,
        user_id: UUID,
        preference_version_id: UUID,
    ) -> PreferenceVersion | None:
        version = self._preference_versions.get(preference_version_id)
        if version is None or version.user_id != user_id:
            return None
        return _copy(version)

    def list_preference_versions(self, user_id: UUID) -> list[PreferenceVersion]:
        versions = [
            version for version in self._preference_versions.values() if version.user_id == user_id
        ]
        return [_copy(item) for item in sorted(versions, key=lambda item: item.version_number)]

    def _require_user(self, user_id: UUID) -> User:
        user = self._users.get(user_id)
        if user is None:
            raise ProfileReferenceError("profile version references an unknown user")
        return user

    def _validate_active_references(self, user: User) -> None:
        if user.active_resume_version_id is not None:
            resume = self._resume_versions.get(user.active_resume_version_id)
            if resume is None or resume.user_id != user.user_id:
                raise ProfileReferenceError("active resume version must belong to the user")
        if user.active_preference_version_id is not None:
            preferences = self._preference_versions.get(user.active_preference_version_id)
            if preferences is None or preferences.user_id != user.user_id:
                raise ProfileReferenceError("active preference version must belong to the user")

    def _clone(self) -> InMemoryProfileRepository:
        clone = InMemoryProfileRepository()
        clone._users = deepcopy(self._users)
        clone._resume_versions = deepcopy(self._resume_versions)
        clone._resume_ids_by_number = deepcopy(self._resume_ids_by_number)
        clone._preference_versions = deepcopy(self._preference_versions)
        clone._preference_ids_by_number = deepcopy(self._preference_ids_by_number)
        return clone

    def _replace_from(self, source: InMemoryProfileRepository) -> None:
        self._users = deepcopy(source._users)
        self._resume_versions = deepcopy(source._resume_versions)
        self._resume_ids_by_number = deepcopy(source._resume_ids_by_number)
        self._preference_versions = deepcopy(source._preference_versions)
        self._preference_ids_by_number = deepcopy(source._preference_ids_by_number)

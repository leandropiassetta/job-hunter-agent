"""Repository port for private versioned profiles."""

from typing import Protocol
from uuid import UUID

from job_hunter.domain.profile import PreferenceVersion, ResumeVersion, User


class ProfileRepository(Protocol):
    def save_user(self, user: User) -> None: ...

    def get_user(self, user_id: UUID) -> User | None: ...

    def get_user_for_share(self, user_id: UUID) -> User | None: ...

    def get_user_for_update(self, user_id: UUID) -> User | None: ...

    def save_resume_version(self, version: ResumeVersion) -> None: ...

    def get_resume_version(
        self,
        user_id: UUID,
        resume_version_id: UUID,
    ) -> ResumeVersion | None: ...

    def list_resume_versions(self, user_id: UUID) -> list[ResumeVersion]: ...

    def save_preference_version(self, version: PreferenceVersion) -> None: ...

    def get_preference_version(
        self,
        user_id: UUID,
        preference_version_id: UUID,
    ) -> PreferenceVersion | None: ...

    def list_preference_versions(self, user_id: UUID) -> list[PreferenceVersion]: ...

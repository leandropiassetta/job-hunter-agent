"""Atomic in-memory Unit of Work for identity lifecycle tests."""

from __future__ import annotations

from types import TracebackType

from job_hunter.application.identity_repository import (
    ExternalIdentityRepository,
    WebSessionRepository,
)
from job_hunter.application.identity_uow import IdentityUnitOfWork
from job_hunter.application.profile_repository import ProfileRepository
from job_hunter.infrastructure.identity_memory_repository import (
    InMemoryExternalIdentityRepository,
    InMemoryWebSessionRepository,
)
from job_hunter.infrastructure.profile_memory_repository import (
    InMemoryProfileRepository,
)


class InMemoryIdentityUnitOfWork:
    identities: ExternalIdentityRepository
    sessions: WebSessionRepository
    profiles: ProfileRepository

    def __init__(
        self,
        identities: InMemoryExternalIdentityRepository,
        sessions: InMemoryWebSessionRepository,
        profiles: InMemoryProfileRepository,
    ) -> None:
        self._committed_identities = identities
        self._committed_sessions = sessions
        self._committed_profiles = profiles
        self.identities = identities._clone()
        self.sessions = sessions._clone()
        self.profiles = profiles._clone()
        self._entered = False
        self._committed = False

    def __enter__(self) -> InMemoryIdentityUnitOfWork:
        self.identities = self._committed_identities._clone()
        self.sessions = self._committed_sessions._clone()
        self.profiles = self._committed_profiles._clone()
        self._entered = True
        self._committed = False
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if exc_type is not None or not self._committed:
            self.rollback()
        self._entered = False

    def commit(self) -> None:
        if not self._entered:
            raise RuntimeError("Identity Unit of Work must be entered before commit")
        if (
            not isinstance(self.identities, InMemoryExternalIdentityRepository)
            or not isinstance(self.sessions, InMemoryWebSessionRepository)
            or not isinstance(self.profiles, InMemoryProfileRepository)
        ):
            raise RuntimeError("in-memory Identity Unit of Work requires memory adapters")
        self._committed_identities._replace_from(self.identities)
        self._committed_sessions._replace_from(self.sessions)
        self._committed_profiles._replace_from(self.profiles)
        self._committed = True

    def rollback(self) -> None:
        if self._entered:
            self.identities = self._committed_identities._clone()
            self.sessions = self._committed_sessions._clone()
            self.profiles = self._committed_profiles._clone()
        self._committed = False


class InMemoryIdentityUnitOfWorkFactory:
    def __init__(
        self,
        *,
        identities: InMemoryExternalIdentityRepository | None = None,
        sessions: InMemoryWebSessionRepository | None = None,
        profiles: InMemoryProfileRepository | None = None,
    ) -> None:
        self.identities = identities or InMemoryExternalIdentityRepository()
        self.sessions = sessions or InMemoryWebSessionRepository()
        self.profiles = profiles or InMemoryProfileRepository()

    def __call__(self) -> IdentityUnitOfWork:
        return InMemoryIdentityUnitOfWork(
            self.identities,
            self.sessions,
            self.profiles,
        )

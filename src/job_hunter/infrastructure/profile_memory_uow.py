"""Transactional in-memory Unit of Work for Profile tests and local validation."""

from __future__ import annotations

from types import TracebackType

from job_hunter.application.profile_repository import ProfileRepository
from job_hunter.application.profile_uow import ProfileUnitOfWork
from job_hunter.infrastructure.profile_memory_repository import (
    InMemoryProfileRepository,
)


class InMemoryProfileUnitOfWork:
    profiles: ProfileRepository

    def __init__(self, committed_repository: InMemoryProfileRepository) -> None:
        self._committed_repository = committed_repository
        self.profiles = committed_repository._clone()
        self._entered = False
        self._committed = False

    def __enter__(self) -> InMemoryProfileUnitOfWork:
        self.profiles = self._committed_repository._clone()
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
            raise RuntimeError("Profile Unit of Work must be entered before commit")
        if not isinstance(self.profiles, InMemoryProfileRepository):
            raise RuntimeError("in-memory Unit of Work requires its repository adapter")
        self._committed_repository._replace_from(self.profiles)
        self._committed = True

    def rollback(self) -> None:
        if self._entered:
            self.profiles = self._committed_repository._clone()
        self._committed = False


class InMemoryProfileUnitOfWorkFactory:
    def __init__(
        self,
        repository: InMemoryProfileRepository | None = None,
    ) -> None:
        self.repository = repository or InMemoryProfileRepository()

    def __call__(self) -> ProfileUnitOfWork:
        return InMemoryProfileUnitOfWork(self.repository)

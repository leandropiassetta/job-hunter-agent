"""Transactional in-memory Unit of Work for deterministic matching."""

from __future__ import annotations

from types import TracebackType

from job_hunter.application.matching_uow import MatchingUnitOfWork
from job_hunter.application.profile_repository import ProfileRepository
from job_hunter.application.repositories import (
    JobCatalogRepository,
    ScoringPolicyVersionRepository,
    UserJobMatchRepository,
)
from job_hunter.infrastructure.memory_repositories import (
    InMemoryJobCatalogRepository,
    InMemoryScoringPolicyVersionRepository,
    InMemoryUserJobMatchRepository,
)
from job_hunter.infrastructure.profile_memory_repository import InMemoryProfileRepository


class InMemoryMatchingUnitOfWork:
    profiles: ProfileRepository
    catalog: JobCatalogRepository
    policies: ScoringPolicyVersionRepository
    matches: UserJobMatchRepository

    def __init__(
        self,
        committed_profiles: InMemoryProfileRepository,
        committed_catalog: InMemoryJobCatalogRepository,
        committed_policies: InMemoryScoringPolicyVersionRepository,
        committed_matches: InMemoryUserJobMatchRepository,
    ) -> None:
        self._committed_profiles = committed_profiles
        self._committed_catalog = committed_catalog
        self._committed_policies = committed_policies
        self._committed_matches = committed_matches
        self.profiles = committed_profiles._clone()
        self.catalog = committed_catalog._clone()
        self.policies = committed_policies._clone()
        self.matches = committed_matches._clone()
        self._entered = False
        self._committed = False

    def __enter__(self) -> InMemoryMatchingUnitOfWork:
        self.profiles = self._committed_profiles._clone()
        self.catalog = self._committed_catalog._clone()
        self.policies = self._committed_policies._clone()
        self.matches = self._committed_matches._clone()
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
            raise RuntimeError("Matching Unit of Work must be entered before commit")
        if not isinstance(self.profiles, InMemoryProfileRepository):
            raise RuntimeError("in-memory Matching Unit of Work requires profile adapter")
        if not isinstance(self.catalog, InMemoryJobCatalogRepository):
            raise RuntimeError("in-memory Matching Unit of Work requires catalog adapter")
        if not isinstance(self.policies, InMemoryScoringPolicyVersionRepository):
            raise RuntimeError("in-memory Matching Unit of Work requires policy adapter")
        if not isinstance(self.matches, InMemoryUserJobMatchRepository):
            raise RuntimeError("in-memory Matching Unit of Work requires match adapter")
        self._committed_profiles._replace_from(self.profiles)
        self._committed_catalog._replace_from(self.catalog)
        self._committed_policies._replace_from(self.policies)
        self._committed_matches._replace_from(self.matches)
        self._committed = True

    def rollback(self) -> None:
        if self._entered:
            self.profiles = self._committed_profiles._clone()
            self.catalog = self._committed_catalog._clone()
            self.policies = self._committed_policies._clone()
            self.matches = self._committed_matches._clone()
        self._committed = False


class InMemoryMatchingUnitOfWorkFactory:
    def __init__(
        self,
        profiles: InMemoryProfileRepository | None = None,
        catalog: InMemoryJobCatalogRepository | None = None,
        policies: InMemoryScoringPolicyVersionRepository | None = None,
        matches: InMemoryUserJobMatchRepository | None = None,
    ) -> None:
        self.profiles = profiles or InMemoryProfileRepository()
        self.catalog = catalog or InMemoryJobCatalogRepository()
        self.policies = policies or InMemoryScoringPolicyVersionRepository()
        self.matches = matches or InMemoryUserJobMatchRepository()

    def __call__(self) -> MatchingUnitOfWork:
        return InMemoryMatchingUnitOfWork(
            self.profiles,
            self.catalog,
            self.policies,
            self.matches,
        )

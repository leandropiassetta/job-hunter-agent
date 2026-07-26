"""Transactional in-memory Unit of Work for catalog use cases."""

from __future__ import annotations

from types import TracebackType

from job_hunter.application.catalog_uow import CatalogUnitOfWork
from job_hunter.application.profile_repository import ProfileRepository
from job_hunter.application.repositories import JobCatalogRepository
from job_hunter.infrastructure.memory_repositories import InMemoryJobCatalogRepository
from job_hunter.infrastructure.profile_memory_repository import InMemoryProfileRepository


class InMemoryCatalogUnitOfWork:
    profiles: ProfileRepository
    catalog: JobCatalogRepository

    def __init__(
        self,
        committed_profiles: InMemoryProfileRepository,
        committed_catalog: InMemoryJobCatalogRepository,
    ) -> None:
        self._committed_profiles = committed_profiles
        self._committed_catalog = committed_catalog
        self.profiles = committed_profiles._clone()
        self.catalog = committed_catalog._clone()
        self._entered = False
        self._committed = False

    def __enter__(self) -> InMemoryCatalogUnitOfWork:
        self.profiles = self._committed_profiles._clone()
        self.catalog = self._committed_catalog._clone()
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
            raise RuntimeError("Catalog Unit of Work must be entered before commit")
        if not isinstance(self.profiles, InMemoryProfileRepository):
            raise RuntimeError("in-memory Catalog Unit of Work requires Profile adapter")
        if not isinstance(self.catalog, InMemoryJobCatalogRepository):
            raise RuntimeError("in-memory Catalog Unit of Work requires Catalog adapter")
        self._committed_profiles._replace_from(self.profiles)
        self._committed_catalog._replace_from(self.catalog)
        self._committed = True

    def rollback(self) -> None:
        if self._entered:
            self.profiles = self._committed_profiles._clone()
            self.catalog = self._committed_catalog._clone()
        self._committed = False


class InMemoryCatalogUnitOfWorkFactory:
    def __init__(
        self,
        profile_repository: InMemoryProfileRepository | None = None,
        catalog_repository: InMemoryJobCatalogRepository | None = None,
    ) -> None:
        self.profile_repository = profile_repository or InMemoryProfileRepository()
        self.catalog_repository = catalog_repository or InMemoryJobCatalogRepository()

    def __call__(self) -> CatalogUnitOfWork:
        return InMemoryCatalogUnitOfWork(
            self.profile_repository,
            self.catalog_repository,
        )

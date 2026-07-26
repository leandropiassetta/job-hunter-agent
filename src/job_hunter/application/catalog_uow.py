"""Transaction boundary for canonical catalog use cases."""

from types import TracebackType
from typing import Protocol, Self

from job_hunter.application.profile_repository import ProfileRepository
from job_hunter.application.repositories import JobCatalogRepository


class CatalogUnitOfWork(Protocol):
    profiles: ProfileRepository
    catalog: JobCatalogRepository

    def __enter__(self) -> Self: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...


class CatalogUnitOfWorkFactory(Protocol):
    def __call__(self) -> CatalogUnitOfWork: ...

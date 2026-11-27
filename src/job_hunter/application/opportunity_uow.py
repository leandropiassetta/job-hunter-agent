"""Unit of Work port for user opportunity interactions."""

from types import TracebackType
from typing import Protocol, Self

from job_hunter.application.opportunity_repository import (
    OpportunityInteractionRepository,
)
from job_hunter.application.profile_repository import ProfileRepository
from job_hunter.application.repositories import JobCatalogRepository


class OpportunityInteractionUnitOfWork(Protocol):
    profiles: ProfileRepository
    catalog: JobCatalogRepository
    interactions: OpportunityInteractionRepository

    def __enter__(self) -> Self: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...


class OpportunityInteractionUnitOfWorkFactory(Protocol):
    def __call__(self) -> OpportunityInteractionUnitOfWork: ...

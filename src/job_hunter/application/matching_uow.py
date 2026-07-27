"""Unit of Work ports for one atomic matching evaluation."""

from types import TracebackType
from typing import Protocol, Self

from job_hunter.application.profile_repository import ProfileRepository
from job_hunter.application.repositories import (
    JobCatalogRepository,
    ScoringPolicyVersionRepository,
    UserJobMatchRepository,
)


class MatchingUnitOfWork(Protocol):
    profiles: ProfileRepository
    catalog: JobCatalogRepository
    policies: ScoringPolicyVersionRepository
    matches: UserJobMatchRepository

    def __enter__(self) -> Self: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...


class MatchingUnitOfWorkFactory(Protocol):
    def __call__(self) -> MatchingUnitOfWork: ...

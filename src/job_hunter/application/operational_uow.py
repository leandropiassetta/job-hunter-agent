"""Transaction boundary for operational source synchronization state."""

from types import TracebackType
from typing import Protocol, Self

from job_hunter.application.operational_repositories import (
    MatchReevaluationAttemptRepository,
    MatchReevaluationJobRepository,
    OperationalSourceSyncStateRepository,
    PublicSourceCacheRepository,
    SourceSyncAttemptRepository,
    SourceSyncJobRepository,
    SourceSyncRetainedBatchRepository,
)


class OperationalUnitOfWork(Protocol):
    jobs: SourceSyncJobRepository
    attempts: SourceSyncAttemptRepository
    states: OperationalSourceSyncStateRepository
    cache: PublicSourceCacheRepository
    retained_batches: SourceSyncRetainedBatchRepository
    match_jobs: MatchReevaluationJobRepository
    match_attempts: MatchReevaluationAttemptRepository

    def __enter__(self) -> Self: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...


class OperationalUnitOfWorkFactory(Protocol):
    def __call__(self) -> OperationalUnitOfWork: ...

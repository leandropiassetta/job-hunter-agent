"""Transaction boundary for Profile use cases."""

from types import TracebackType
from typing import Protocol, Self

from job_hunter.application.profile_repository import ProfileRepository


class ProfileUnitOfWork(Protocol):
    profiles: ProfileRepository

    def __enter__(self) -> Self: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...


class ProfileUnitOfWorkFactory(Protocol):
    def __call__(self) -> ProfileUnitOfWork: ...

"""Transaction boundary for identity lifecycle operations."""

from types import TracebackType
from typing import Protocol, Self

from job_hunter.application.identity_repository import (
    ExternalIdentityRepository,
    OidcAuthorizationAttemptRepository,
    WebSessionRepository,
)
from job_hunter.application.profile_repository import ProfileRepository


class IdentityUnitOfWork(Protocol):
    identities: ExternalIdentityRepository
    sessions: WebSessionRepository
    authorization_attempts: OidcAuthorizationAttemptRepository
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


class IdentityUnitOfWorkFactory(Protocol):
    def __call__(self) -> IdentityUnitOfWork: ...

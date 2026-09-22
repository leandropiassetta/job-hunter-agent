"""SQLAlchemy Unit of Work for identities and web sessions."""

from __future__ import annotations

from types import TracebackType

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from job_hunter.application.identity_repository import (
    ExternalIdentityRepository,
    OidcAuthorizationAttemptRepository,
    WebSessionRepository,
)
from job_hunter.application.identity_uow import IdentityUnitOfWork
from job_hunter.application.profile_repository import ProfileRepository
from job_hunter.infrastructure.database.errors import raise_identity_store_error
from job_hunter.infrastructure.database.identity_repository import (
    SqlAlchemyExternalIdentityRepository,
    SqlAlchemyOidcAuthorizationAttemptRepository,
    SqlAlchemyWebSessionRepository,
)
from job_hunter.infrastructure.database.profile_repository import (
    SqlAlchemyProfileRepository,
)


class SqlAlchemyIdentityUnitOfWork:
    identities: ExternalIdentityRepository
    sessions: WebSessionRepository
    authorization_attempts: OidcAuthorizationAttemptRepository
    profiles: ProfileRepository

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory
        self._session: Session | None = None
        self._committed = False

    def __enter__(self) -> SqlAlchemyIdentityUnitOfWork:
        self._session = self._session_factory()
        self.identities = SqlAlchemyExternalIdentityRepository(self._session)
        self.sessions = SqlAlchemyWebSessionRepository(self._session)
        self.authorization_attempts = SqlAlchemyOidcAuthorizationAttemptRepository(self._session)
        self.profiles = SqlAlchemyProfileRepository(self._session)
        self._committed = False
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        try:
            if exc_type is not None or not self._committed:
                self.rollback()
        finally:
            if self._session is not None:
                self._session.close()
                self._session = None

    def commit(self) -> None:
        session = self._require_session()
        try:
            session.commit()
        except SQLAlchemyError as error:
            session.rollback()
            raise_identity_store_error(error)
        self._committed = True

    def rollback(self) -> None:
        if self._session is not None:
            self._session.rollback()
        self._committed = False

    def _require_session(self) -> Session:
        if self._session is None:
            raise RuntimeError("Identity Unit of Work must be entered before use")
        return self._session


class SqlAlchemyIdentityUnitOfWorkFactory:
    def __init__(self, engine: Engine) -> None:
        self._session_factory = sessionmaker(
            bind=engine,
            autoflush=False,
            expire_on_commit=False,
        )

    def __call__(self) -> IdentityUnitOfWork:
        return SqlAlchemyIdentityUnitOfWork(self._session_factory)

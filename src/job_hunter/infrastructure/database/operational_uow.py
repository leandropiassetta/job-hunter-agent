"""SQLAlchemy Unit of Work for short operational source transactions."""

from __future__ import annotations

from types import TracebackType

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from job_hunter.application.operational_errors import OperationalPersistenceError
from job_hunter.application.operational_repositories import (
    MatchReevaluationAttemptRepository,
    MatchReevaluationJobRepository,
    OperationalSourceSyncStateRepository,
    PublicSourceCacheRepository,
    SourceSyncAttemptRepository,
    SourceSyncJobRepository,
    SourceSyncRetainedBatchRepository,
)
from job_hunter.application.operational_uow import OperationalUnitOfWork
from job_hunter.infrastructure.database.matching_operational_repository import (
    SqlAlchemyMatchReevaluationAttemptRepository,
    SqlAlchemyMatchReevaluationJobRepository,
)
from job_hunter.infrastructure.database.operational_repository import (
    SqlAlchemyOperationalSourceSyncStateRepository,
    SqlAlchemyPublicSourceCacheRepository,
    SqlAlchemySourceSyncAttemptRepository,
    SqlAlchemySourceSyncJobRepository,
    SqlAlchemySourceSyncRetainedBatchRepository,
)


class SqlAlchemyOperationalUnitOfWork:
    jobs: SourceSyncJobRepository
    attempts: SourceSyncAttemptRepository
    states: OperationalSourceSyncStateRepository
    cache: PublicSourceCacheRepository
    retained_batches: SourceSyncRetainedBatchRepository
    match_jobs: MatchReevaluationJobRepository
    match_attempts: MatchReevaluationAttemptRepository

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory
        self._session: Session | None = None
        self._committed = False

    def __enter__(self) -> SqlAlchemyOperationalUnitOfWork:
        self._session = self._session_factory()
        self.jobs = SqlAlchemySourceSyncJobRepository(self._session)
        self.attempts = SqlAlchemySourceSyncAttemptRepository(self._session)
        self.states = SqlAlchemyOperationalSourceSyncStateRepository(self._session)
        self.cache = SqlAlchemyPublicSourceCacheRepository(self._session)
        self.retained_batches = SqlAlchemySourceSyncRetainedBatchRepository(self._session)
        self.match_jobs = SqlAlchemyMatchReevaluationJobRepository(self._session)
        self.match_attempts = SqlAlchemyMatchReevaluationAttemptRepository(self._session)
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
            raise OperationalPersistenceError("operational commit failed") from error
        self._committed = True

    def rollback(self) -> None:
        if self._session is not None:
            self._session.rollback()
        self._committed = False

    def _require_session(self) -> Session:
        if self._session is None:
            raise RuntimeError("Operational Unit of Work must be entered before use")
        return self._session


class SqlAlchemyOperationalUnitOfWorkFactory:
    def __init__(self, engine: Engine) -> None:
        self._session_factory = sessionmaker(
            bind=engine,
            autoflush=False,
            expire_on_commit=False,
        )

    def __call__(self) -> OperationalUnitOfWork:
        return SqlAlchemyOperationalUnitOfWork(self._session_factory)

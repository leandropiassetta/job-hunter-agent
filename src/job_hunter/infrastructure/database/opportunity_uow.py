"""SQLAlchemy Unit of Work for user opportunity interactions."""

from __future__ import annotations

from types import TracebackType

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from job_hunter.application.opportunity_repository import (
    OpportunityInteractionRepository,
)
from job_hunter.application.opportunity_uow import (
    OpportunityInteractionUnitOfWork,
)
from job_hunter.application.profile_repository import ProfileRepository
from job_hunter.application.repositories import JobCatalogRepository
from job_hunter.infrastructure.database.catalog_repository import (
    SqlAlchemyJobCatalogRepository,
)
from job_hunter.infrastructure.database.errors import (
    raise_opportunity_interaction_store_error,
)
from job_hunter.infrastructure.database.opportunity_repository import (
    SqlAlchemyOpportunityInteractionRepository,
)
from job_hunter.infrastructure.database.profile_repository import (
    SqlAlchemyProfileRepository,
)


class SqlAlchemyOpportunityInteractionUnitOfWork:
    profiles: ProfileRepository
    catalog: JobCatalogRepository
    interactions: OpportunityInteractionRepository

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory
        self._session: Session | None = None
        self._committed = False

    def __enter__(self) -> SqlAlchemyOpportunityInteractionUnitOfWork:
        self._session = self._session_factory()
        self.profiles = SqlAlchemyProfileRepository(self._session)
        self.catalog = SqlAlchemyJobCatalogRepository(self._session)
        self.interactions = SqlAlchemyOpportunityInteractionRepository(self._session)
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
            raise_opportunity_interaction_store_error(error)
        self._committed = True

    def rollback(self) -> None:
        if self._session is not None:
            self._session.rollback()
        self._committed = False

    def _require_session(self) -> Session:
        if self._session is None:
            raise RuntimeError("Opportunity Interaction Unit of Work must be entered before use")
        return self._session


class SqlAlchemyOpportunityInteractionUnitOfWorkFactory:
    def __init__(self, engine: Engine) -> None:
        self._session_factory = sessionmaker(
            bind=engine,
            autoflush=False,
            expire_on_commit=False,
        )

    def __call__(self) -> OpportunityInteractionUnitOfWork:
        return SqlAlchemyOpportunityInteractionUnitOfWork(self._session_factory)

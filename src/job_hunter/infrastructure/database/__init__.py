"""PostgreSQL infrastructure for durable operational state."""

from job_hunter.infrastructure.database.catalog_uow import (
    SqlAlchemyCatalogUnitOfWorkFactory,
)
from job_hunter.infrastructure.database.engine import create_database_engine
from job_hunter.infrastructure.database.matching_uow import (
    SqlAlchemyMatchingUnitOfWorkFactory,
)
from job_hunter.infrastructure.database.profile_uow import (
    SqlAlchemyProfileUnitOfWorkFactory,
)

__all__ = [
    "SqlAlchemyCatalogUnitOfWorkFactory",
    "SqlAlchemyMatchingUnitOfWorkFactory",
    "SqlAlchemyProfileUnitOfWorkFactory",
    "create_database_engine",
]

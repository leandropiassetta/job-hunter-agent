"""PostgreSQL infrastructure for durable operational state."""

from job_hunter.infrastructure.database.catalog_uow import (
    SqlAlchemyCatalogUnitOfWorkFactory,
)
from job_hunter.infrastructure.database.engine import create_database_engine
from job_hunter.infrastructure.database.identity_uow import (
    SqlAlchemyIdentityUnitOfWorkFactory,
)
from job_hunter.infrastructure.database.matching_uow import (
    SqlAlchemyMatchingUnitOfWorkFactory,
)
from job_hunter.infrastructure.database.operational_uow import (
    SqlAlchemyOperationalUnitOfWorkFactory,
)
from job_hunter.infrastructure.database.opportunity_uow import (
    SqlAlchemyOpportunityInteractionUnitOfWorkFactory,
)
from job_hunter.infrastructure.database.profile_uow import (
    SqlAlchemyProfileUnitOfWorkFactory,
)

__all__ = [
    "SqlAlchemyCatalogUnitOfWorkFactory",
    "SqlAlchemyIdentityUnitOfWorkFactory",
    "SqlAlchemyMatchingUnitOfWorkFactory",
    "SqlAlchemyOpportunityInteractionUnitOfWorkFactory",
    "SqlAlchemyOperationalUnitOfWorkFactory",
    "SqlAlchemyProfileUnitOfWorkFactory",
    "create_database_engine",
]

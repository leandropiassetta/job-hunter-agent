"""Infrastructure adapters for local deterministic validation."""

from job_hunter.infrastructure.memory_repositories import (
    InMemoryApplicationRepository,
    InMemoryJobCatalogRepository,
    InMemorySourceSyncStateRepository,
    InMemoryUserJobMatchRepository,
)
from job_hunter.infrastructure.profile_memory_repository import InMemoryProfileRepository
from job_hunter.infrastructure.profile_memory_uow import (
    InMemoryProfileUnitOfWorkFactory,
)

__all__ = [
    "InMemoryApplicationRepository",
    "InMemoryJobCatalogRepository",
    "InMemoryProfileRepository",
    "InMemoryProfileUnitOfWorkFactory",
    "InMemorySourceSyncStateRepository",
    "InMemoryUserJobMatchRepository",
]

"""Compose the continuous feed worker over PostgreSQL (ADR-0027)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import httpx
from sqlalchemy import Engine

from job_hunter.application.catalog import CatalogService
from job_hunter.application.feed_worker import FeedCycleRunner, FeedSource, utc_now
from job_hunter.application.matching import MatchingService
from job_hunter.application.matching_invalidation import MatchingInvalidationService
from job_hunter.application.matching_operations import MatchReevaluationOperationsService
from job_hunter.application.matching_worker import (
    InitialMatchingScheduler,
    MatchingReevaluationScheduler,
    MatchingReevaluationWorker,
)
from job_hunter.application.operations import SourceOperationsService
from job_hunter.application.source_worker import PublicSourceRuntime
from job_hunter.config.feed_models import FeedWorkerConfig
from job_hunter.config.matching_operations_models import MatchingOperationsConfig
from job_hunter.config.models import BusinessRules
from job_hunter.infrastructure.database import (
    SqlAlchemyCatalogUnitOfWorkFactory,
    SqlAlchemyMatchingUnitOfWorkFactory,
    SqlAlchemyOperationalUnitOfWorkFactory,
)
from job_hunter.infrastructure.database.feed_query import PostgreSQLFeedQuery
from job_hunter.infrastructure.greenhouse_runtime import build_greenhouse_runtime
from job_hunter.infrastructure.local_curated_sources import curated_feed_sources
from job_hunter.infrastructure.local_greenhouse_source import load_local_greenhouse_source


def greenhouse_feed_sources(
    paths: list[Path],
    *,
    allowed_root: Path,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[FeedSource]:
    """One feed source per reviewed file; each load validates root and approval."""

    def loader(path: Path) -> Callable[[], PublicSourceRuntime]:
        return lambda: build_greenhouse_runtime(
            load_local_greenhouse_source(path, allowed_root=allowed_root),
            transport=transport,
        )

    return [FeedSource(name=str(path), load=loader(path)) for path in paths]


def configured_feed_sources(
    config: FeedWorkerConfig,
    *,
    allowed_root: Path,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[FeedSource]:
    """Version 2 reads the curated list; version 1 keeps Greenhouse files."""

    if config.curated_sources is not None:
        return curated_feed_sources(
            config.curated_sources,
            allowed_root=allowed_root,
            transport=transport,
        )
    return greenhouse_feed_sources(
        config.greenhouse_sources,
        allowed_root=allowed_root,
        transport=transport,
    )


def build_feed_cycle_runner(
    engine: Engine,
    *,
    config: FeedWorkerConfig,
    rules: BusinessRules,
    matching_operations: MatchingOperationsConfig,
    sources: list[FeedSource],
    worker_id: str,
    should_stop: Callable[[], bool] = lambda: False,
    clock: Callable[[], datetime] = utc_now,
) -> FeedCycleRunner:
    matching_factory = SqlAlchemyMatchingUnitOfWorkFactory(engine)
    operational_factory = SqlAlchemyOperationalUnitOfWorkFactory(engine)
    invalidation = MatchingInvalidationService(matching_factory)
    matching = MatchingService(matching_factory)
    match_operations = MatchReevaluationOperationsService(operational_factory)
    return FeedCycleRunner(
        sources=sources,
        source_operations=SourceOperationsService(operational_factory),
        catalog=CatalogService(SqlAlchemyCatalogUnitOfWorkFactory(engine)),
        feed_query=PostgreSQLFeedQuery(engine),
        initial_scheduler=InitialMatchingScheduler(
            PostgreSQLFeedQuery(engine),
            invalidation,
            matching,
            match_operations,
            matching_operations,
        ),
        reevaluation_scheduler=MatchingReevaluationScheduler(
            invalidation,
            match_operations,
            matching_operations,
        ),
        matching_worker=MatchingReevaluationWorker(
            invalidation,
            matching,
            match_operations,
            rules,
            clock=clock,
        ),
        rules=rules,
        config=config,
        worker_id=worker_id,
        should_stop=should_stop,
        clock=clock,
    )

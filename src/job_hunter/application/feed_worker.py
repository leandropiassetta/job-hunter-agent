"""Continuous feed worker composed from the existing use cases (ADR-0027)."""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from pydantic import ConfigDict, Field

from job_hunter.application.catalog import CatalogService
from job_hunter.application.feed import FeedQuery, InitialMatchingCursor
from job_hunter.application.matching_worker import (
    InitialMatchingScheduler,
    InitialMatchingScheduleResult,
    MatchingReevaluationScheduler,
    MatchingReevaluationWorker,
    MatchingScheduleResult,
    MatchingWorkerRunStatus,
)
from job_hunter.application.operations import SourceOperationsService
from job_hunter.application.public_sources import PublicSourceConnectorError
from job_hunter.application.source_worker import (
    PublicSourceJobWorker,
    PublicSourceRuntime,
    PublicSourceScheduler,
    SourceWorkerRunResult,
)
from job_hunter.config.feed_models import FeedWorkerConfig
from job_hunter.config.models import BusinessRules
from job_hunter.domain.models import DomainModel


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class FeedSource:
    """One configured source; ``load`` may fail without affecting the others."""

    name: str
    load: Callable[[], PublicSourceRuntime]


class ImmutableFeedResult(DomainModel):
    model_config = ConfigDict(frozen=True)


class FeedSourceOutcome(ImmutableFeedResult):
    name: str
    source_id: str | None = None
    run: SourceWorkerRunResult | None = None
    error_code: str | None = Field(default=None, max_length=100)


class FeedUserOutcome(ImmutableFeedResult):
    user_id: UUID
    initial: InitialMatchingScheduleResult | None = None
    reevaluation: MatchingScheduleResult | None = None
    jobs_run: int = Field(default=0, ge=0)
    evaluations_created: int = Field(default=0, ge=0)
    jobs_failed: int = Field(default=0, ge=0)
    error_code: str | None = Field(default=None, max_length=100)


class FeedCycleResult(ImmutableFeedResult):
    started_at: datetime
    finished_at: datetime
    stopped_early: bool
    sources: tuple[FeedSourceOutcome, ...]
    users: tuple[FeedUserOutcome, ...]
    cache_purge_error: str | None = Field(default=None, max_length=100)
    user_listing_error: str | None = Field(default=None, max_length=100)


class FeedCycleRunner:
    """Run one feed cycle: every source, then every user with an active profile.

    A failure is recorded in the outcome of its own source or user and never
    stops the others. ``should_stop`` is checked between steps, so the step in
    progress finishes and leases are released by the existing use cases. The
    per-user scan positions live in memory: they are traversal positions only,
    and losing them restarts the traversal with idempotent scheduling.
    """

    def __init__(
        self,
        *,
        sources: Sequence[FeedSource],
        source_operations: SourceOperationsService,
        catalog: CatalogService,
        feed_query: FeedQuery,
        initial_scheduler: InitialMatchingScheduler,
        reevaluation_scheduler: MatchingReevaluationScheduler,
        matching_worker: MatchingReevaluationWorker,
        rules: BusinessRules,
        config: FeedWorkerConfig,
        worker_id: str,
        should_stop: Callable[[], bool] = lambda: False,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._sources = tuple(sources)
        self._source_operations = source_operations
        self._catalog = catalog
        self._feed_query = feed_query
        self._initial_scheduler = initial_scheduler
        self._reevaluation_scheduler = reevaluation_scheduler
        self._matching_worker = matching_worker
        self._rules = rules
        self._config = config
        self._worker_id = worker_id
        self._should_stop = should_stop
        self._clock = clock
        self._initial_cursors: dict[UUID, InitialMatchingCursor | None] = {}
        self._reevaluation_cursors: dict[UUID, UUID | None] = {}

    def run_cycle(self) -> FeedCycleResult:
        started_at = self._clock()
        sources: list[FeedSourceOutcome] = []
        users: list[FeedUserOutcome] = []
        stopped = False
        cache_purge_error: str | None = None
        user_listing_error: str | None = None
        if self._sources and not self._should_stop():
            try:
                self._source_operations.purge_expired_cache(started_at)
            except Exception as error:  # noqa: BLE001 - recorded; never blocks collection
                cache_purge_error = _error_code("cache", error)
        for source in self._sources:
            if self._should_stop():
                stopped = True
                break
            sources.append(self._run_source(source))
        after_user_id: UUID | None = None
        while not stopped:
            if self._should_stop():
                stopped = True
                break
            try:
                page = self._feed_query.list_feed_users(
                    after_user_id=after_user_id,
                    limit=self._config.user_page_size,
                )
            except Exception as error:  # noqa: BLE001 - recorded, retried next cycle
                user_listing_error = _error_code("users", error)
                break
            for user_id in page:
                if self._should_stop():
                    stopped = True
                    break
                users.append(self._run_user(user_id))
            if len(page) < self._config.user_page_size or not page:
                break
            after_user_id = page[-1]
        return FeedCycleResult(
            started_at=started_at,
            finished_at=self._clock(),
            stopped_early=stopped,
            sources=tuple(sources),
            users=tuple(users),
            cache_purge_error=cache_purge_error,
            user_listing_error=user_listing_error,
        )

    def _run_source(self, source: FeedSource) -> FeedSourceOutcome:
        source_id: str | None = None
        try:
            runtime = source.load()
            source_id = runtime.source_id
            PublicSourceScheduler(self._source_operations).schedule(
                runtime,
                scheduled_at=self._clock(),
            )
            run = asyncio.run(
                PublicSourceJobWorker(
                    self._source_operations,
                    self._catalog,
                    runtime,
                    clock=self._clock,
                ).run_once(worker_id=self._worker_id)
            )
        except PublicSourceConnectorError as error:
            return FeedSourceOutcome(name=source.name, source_id=source_id, error_code=error.code)
        except Exception as error:  # noqa: BLE001 - one source never stops the others
            return FeedSourceOutcome(
                name=source.name,
                source_id=source_id,
                error_code=_error_code("source", error),
            )
        return FeedSourceOutcome(
            name=source.name,
            source_id=source_id,
            run=run,
            error_code=run.error_code,
        )

    def _run_user(self, user_id: UUID) -> FeedUserOutcome:
        initial: InitialMatchingScheduleResult | None = None
        reevaluation: MatchingScheduleResult | None = None
        jobs_run = 0
        created = 0
        failed = 0
        try:
            initial = self._initial_scheduler.schedule_user(
                user_id=user_id,
                rules=self._rules,
                inspected_at=self._clock(),
                quota=self._config.max_initial_matches_per_user,
                after=self._initial_cursors.get(user_id),
            )
            self._initial_cursors[user_id] = initial.next_cursor
            if self._should_stop():
                return FeedUserOutcome(user_id=user_id, initial=initial)
            reevaluation = self._reevaluation_scheduler.schedule_user(
                user_id=user_id,
                rules=self._rules,
                inspected_at=self._clock(),
                after_opportunity_id=self._reevaluation_cursors.get(user_id),
            )
            self._reevaluation_cursors[user_id] = reevaluation.next_cursor
            for _ in range(self._config.max_matching_jobs_per_user):
                if self._should_stop():
                    break
                run = self._matching_worker.run_once(
                    worker_id=self._worker_id,
                    user_id=user_id,
                )
                if run.status is MatchingWorkerRunStatus.NO_JOB:
                    break
                jobs_run += 1
                created += int(run.evaluation_created)
                failed += int(run.status is MatchingWorkerRunStatus.FAILED)
        except Exception as error:  # noqa: BLE001 - one user never stops the others
            return FeedUserOutcome(
                user_id=user_id,
                initial=initial,
                reevaluation=reevaluation,
                jobs_run=jobs_run,
                evaluations_created=created,
                jobs_failed=failed,
                error_code=_error_code("user", error),
            )
        return FeedUserOutcome(
            user_id=user_id,
            initial=initial,
            reevaluation=reevaluation,
            jobs_run=jobs_run,
            evaluations_created=created,
            jobs_failed=failed,
        )


class FeedWorkerLoop:
    """Repeat cycles until stopped; the wait between cycles is interruptible."""

    def __init__(
        self,
        runner: FeedCycleRunner,
        *,
        interval_seconds: int,
        stop_event: threading.Event,
        max_cycles: int | None = None,
        on_cycle: Callable[[FeedCycleResult], None] = lambda _: None,
    ) -> None:
        self._runner = runner
        self._interval_seconds = interval_seconds
        self._stop_event = stop_event
        self._max_cycles = max_cycles
        self._on_cycle = on_cycle

    def run(self) -> int:
        cycles = 0
        while not self._stop_event.is_set():
            self._on_cycle(self._runner.run_cycle())
            cycles += 1
            if self._max_cycles is not None and cycles >= self._max_cycles:
                break
            self._stop_event.wait(self._interval_seconds)
        return cycles


def _error_code(prefix: str, error: Exception) -> str:
    return f"{prefix}_{type(error).__name__.casefold()}"[:100]

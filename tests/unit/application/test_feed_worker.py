"""Continuous feed worker composition (ADR-0027, decisions 1, 5 and 6)."""

from __future__ import annotations

import threading
from datetime import datetime, timedelta
from pathlib import Path
from uuid import UUID

from pydantic import AnyHttpUrl, AwareDatetime

from job_hunter.application.catalog import CatalogService
from job_hunter.application.feed import InitialMatchingCandidate, InitialMatchingCursor
from job_hunter.application.feed_worker import (
    FeedCycleRunner,
    FeedSource,
    FeedWorkerLoop,
)
from job_hunter.application.matching import MatchingService
from job_hunter.application.matching_invalidation import MatchingInvalidationService
from job_hunter.application.matching_operations import MatchReevaluationOperationsService
from job_hunter.application.matching_worker import (
    InitialMatchingScheduler,
    MatchingReevaluationScheduler,
    MatchingReevaluationWorker,
)
from job_hunter.application.operations import SourceOperationsService
from job_hunter.application.profile import ProfileService
from job_hunter.application.public_sources import (
    PublicCollectionBatch,
    PublicJobRecord,
    PublicSourceConnectorError,
)
from job_hunter.application.source_worker import PublicSourceRuntime
from job_hunter.config.feed_models import FeedWorkerConfig
from job_hunter.config.matching_operations_models import MatchingOperationsConfig
from job_hunter.config.models import BusinessRules
from job_hunter.domain.catalog import CatalogScope, SourcePostingContent
from job_hunter.domain.enums import (
    JobAvailability,
    MatchAnalysisStatus,
    SourceAccessMethod,
    WorkMode,
)
from job_hunter.domain.operations import OperationalJobStatus
from job_hunter.infrastructure.catalog_memory_uow import InMemoryCatalogUnitOfWorkFactory
from job_hunter.infrastructure.local_profile_import import build_local_profile_import
from job_hunter.infrastructure.matching_memory_uow import InMemoryMatchingUnitOfWorkFactory
from job_hunter.infrastructure.memory_repositories import InMemoryJobCatalogRepository
from job_hunter.infrastructure.operational_memory_uow import (
    InMemoryOperationalUnitOfWorkFactory,
)
from job_hunter.infrastructure.profile_memory_repository import InMemoryProfileRepository
from job_hunter.infrastructure.profile_memory_uow import InMemoryProfileUnitOfWorkFactory

_ACTIVE = {
    OperationalJobStatus.PENDING,
    OperationalJobStatus.RUNNING,
    OperationalJobStatus.RETRY_SCHEDULED,
}


class _Connector:
    def __init__(self, source_id: str, job_ids: list[str]) -> None:
        self.source_id = source_id
        self.job_ids = job_ids
        self.calls = 0

    async def collect(self, *, retrieved_at: AwareDatetime) -> PublicCollectionBatch:
        self.calls += 1
        return PublicCollectionBatch(
            source_id=self.source_id,
            retrieved_at=retrieved_at,
            source_reference=f"https://{self.source_id}.example.test/api",
            ingestion_method=SourceAccessMethod.OFFICIAL_API,
            adapter_version="ficticio-1",
            schema_version="1",
            response_sha256=format(len(self.job_ids) + 1, "064x"),
            total_reported=len(self.job_ids),
            complete_listing=True,
            records=tuple(
                PublicJobRecord(
                    original_id=job_id,
                    original_url=AnyHttpUrl(f"https://{self.source_id}.example.test/{job_id}"),
                    payload_sha256=format(index + 1, "064x"),
                    artifact_sha256=format(index + 1, "064x"),
                    content=SourcePostingContent(
                        availability=JobAvailability.OPEN,
                        title=f"Pessoa Desenvolvedora Ficticia {job_id}",
                        company="Empresa Ficticia",
                        country_code="BR",
                        work_mode=WorkMode.REMOTE,
                        description="Vaga inteiramente ficticia para o feed.",
                    ),
                )
                for index, job_id in enumerate(self.job_ids)
            ),
        )


class _FailingConnector:
    async def collect(self, *, retrieved_at: AwareDatetime) -> PublicCollectionBatch:
        raise PublicSourceConnectorError("falha remota ficticia", code="remote_unavailable")


def _runtime(source_id: str, connector: object, digit: str) -> PublicSourceRuntime:
    return PublicSourceRuntime(
        source_id=source_id,
        source_config_sha256=digit * 64,
        cache_key=digit * 64,
        cache_ttl_seconds=0,
        poll_interval_seconds=60,
        max_attempts=2,
        base_backoff_seconds=10,
        max_backoff_seconds=60,
        jitter_seconds=0,
        lease_seconds=30,
        connector=connector,  # type: ignore[arg-type]
    )


class _MemoryFeedQuery:
    """Test double of the feed query over the in-memory repositories."""

    def __init__(self, env: _Env) -> None:
        self._env = env

    def list_feed_users(self, *, after_user_id: UUID | None, limit: int) -> list[UUID]:
        users = sorted(self._env.users)
        return [item for item in users if after_user_id is None or item > after_user_id][:limit]

    def list_initial_matching_candidates(
        self,
        user_id: UUID,
        *,
        after: InitialMatchingCursor | None,
        limit: int,
    ) -> list[InitialMatchingCandidate]:
        env = self._env
        active = {
            job.opportunity_id
            for job in env.operational.matching_jobs.list_all()
            if job.user_id == user_id and job.status in _ACTIVE
        }
        items = []
        for scope in (CatalogScope.shared(), CatalogScope.private(user_id)):
            for opportunity in env.catalog.list_opportunities(scope):
                match = env.matching_factory.matches.get_match(user_id, opportunity.opportunity_id)
                if match is not None and match.current_evaluation_id is not None:
                    continue
                if opportunity.opportunity_id in active:
                    continue
                items.append(
                    InitialMatchingCandidate(
                        opportunity_id=opportunity.opportunity_id,
                        opportunity_scope=scope,
                        updated_at=opportunity.updated_at,
                    )
                )
        items.sort(key=lambda item: (item.updated_at, item.opportunity_id), reverse=True)
        return [
            item
            for item in items
            if after is None
            or (item.updated_at, item.opportunity_id) < (after.updated_at, after.opportunity_id)
        ][:limit]


class _Env:
    def __init__(
        self,
        reference_time: datetime,
        rules: BusinessRules,
        *,
        users: int = 1,
        max_jobs: int = 25,
        max_initial: int = 25,
    ) -> None:
        self.clock_value = reference_time
        self.rules = rules
        self.profiles = InMemoryProfileRepository()
        self.catalog = InMemoryJobCatalogRepository()
        self.users: list[UUID] = []
        profile_service = ProfileService(InMemoryProfileUnitOfWorkFactory(self.profiles))
        base = build_local_profile_import(
            Path("config/profile_import.example.toml"),
            allowed_root=Path("config"),
            recorded_at=reference_time,
        )
        for index in range(users):
            user_id = UUID(int=base.user_id.int + index)
            profile_service.import_profile(base.model_copy(update={"user_id": user_id}))
            self.users.append(user_id)
        self.catalog_factory = InMemoryCatalogUnitOfWorkFactory(self.profiles, self.catalog)
        self.matching_factory = InMemoryMatchingUnitOfWorkFactory(
            profiles=self.profiles, catalog=self.catalog
        )
        self.operational = InMemoryOperationalUnitOfWorkFactory()
        self.config = FeedWorkerConfig(
            cycle_interval_seconds=10,
            user_page_size=1,
            max_initial_matches_per_user=max_initial,
            max_matching_jobs_per_user=max_jobs,
        )
        self.stop_after_sources = False
        self.sources_run = 0

    def clock(self) -> datetime:
        return self.clock_value

    def runner(
        self,
        sources: list[FeedSource],
        *,
        initial: InitialMatchingScheduler | None = None,
    ) -> FeedCycleRunner:
        operations_config = MatchingOperationsConfig(
            scan_batch_size=10,
            max_attempts=2,
            base_backoff_seconds=10,
            max_backoff_seconds=60,
            jitter_seconds=0,
            lease_seconds=30,
        )
        invalidation = MatchingInvalidationService(self.matching_factory)
        matching = MatchingService(self.matching_factory)
        operations = MatchReevaluationOperationsService(self.operational)
        return FeedCycleRunner(
            sources=sources,
            source_operations=SourceOperationsService(self.operational),
            catalog=CatalogService(self.catalog_factory),
            feed_query=_MemoryFeedQuery(self),
            initial_scheduler=initial
            or InitialMatchingScheduler(
                _MemoryFeedQuery(self), invalidation, matching, operations, operations_config
            ),
            reevaluation_scheduler=MatchingReevaluationScheduler(
                invalidation, operations, operations_config
            ),
            matching_worker=MatchingReevaluationWorker(
                invalidation, matching, operations, self.rules, clock=self.clock
            ),
            rules=self.rules,
            config=self.config,
            worker_id="feed-worker-ficticio",
            should_stop=lambda: self.stop_after_sources and self.sources_run > 0,
            clock=self.clock,
        )

    def source(self, name: str, runtime: PublicSourceRuntime) -> FeedSource:
        def load() -> PublicSourceRuntime:
            self.sources_run += 1
            return runtime

        return FeedSource(name=name, load=load)

    def evaluated(self, user_id: UUID) -> int:
        return sum(
            1
            for opportunity in self.catalog.list_opportunities(CatalogScope.shared())
            if (
                match := self.matching_factory.matches.get_match(
                    user_id, opportunity.opportunity_id
                )
            )
            is not None
            and match.analysis_status is MatchAnalysisStatus.COMPLETED
        )


def test_one_cycle_collects_and_evaluates_new_jobs_for_every_user(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    env = _Env(reference_time, rules, users=2)
    connector = _Connector("fonte-a", ["1", "2"])

    result = env.runner([env.source("fonte-a", _runtime("fonte-a", connector, "a"))]).run_cycle()

    assert [item.error_code for item in result.sources] == [None]
    assert result.sources[0].run is not None
    assert result.sources[0].run.created_count == 2
    assert [item.user_id for item in result.users] == env.users
    assert all(item.error_code is None for item in result.users)
    assert all(item.evaluations_created == 2 for item in result.users)
    assert all(env.evaluated(user_id) == 2 for user_id in env.users)
    assert not result.stopped_early


def test_failing_sources_do_not_stop_independent_sources_or_users(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    env = _Env(reference_time, rules)

    def invalid_config() -> PublicSourceRuntime:
        raise PublicSourceConnectorError("configuracao invalida", code="source_not_approved")

    def broken_runtime() -> PublicSourceRuntime:
        raise RuntimeError("falha inesperada ficticia")

    result = env.runner(
        [
            FeedSource(name="invalida", load=invalid_config),
            FeedSource(name="quebrada", load=broken_runtime),
            env.source("remota", _runtime("fonte-b", _FailingConnector(), "b")),
            env.source("valida", _runtime("fonte-a", _Connector("fonte-a", ["1"]), "a")),
        ]
    ).run_cycle()

    assert [item.error_code for item in result.sources] == [
        "source_not_approved",
        "source_runtimeerror",
        "remote_unavailable",
        None,
    ]
    assert result.users[0].evaluations_created == 1


def test_one_failing_user_does_not_stop_the_others(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    env = _Env(reference_time, rules, users=2)
    failing_user = env.users[0]
    runner = env.runner(
        [env.source("fonte-a", _runtime("fonte-a", _Connector("fonte-a", ["1"]), "a"))]
    )
    real = runner._initial_scheduler  # noqa: SLF001 - wrap the composed scheduler

    class _FailFirst(InitialMatchingScheduler):
        def __init__(self) -> None:
            pass

        def schedule_user(self, **kwargs):  # type: ignore[no-untyped-def]
            if kwargs["user_id"] == failing_user:
                raise RuntimeError("falha ficticia do usuario")
            return real.schedule_user(**kwargs)

    runner._initial_scheduler = _FailFirst()  # noqa: SLF001

    result = runner.run_cycle()

    assert [item.error_code for item in result.users] == ["user_runtimeerror", None]
    assert env.evaluated(failing_user) == 0
    assert env.evaluated(env.users[1]) == 1


def test_quotas_bound_work_per_user_and_the_rest_follows_next_cycles(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    env = _Env(reference_time, rules, max_initial=2, max_jobs=1)
    connector = _Connector("fonte-a", ["1", "2", "3"])
    runner = env.runner([env.source("fonte-a", _runtime("fonte-a", connector, "a"))])
    user_id = env.users[0]

    first = runner.run_cycle()
    env.clock_value += timedelta(seconds=61)
    second = runner.run_cycle()
    env.clock_value += timedelta(seconds=61)
    third = runner.run_cycle()

    assert first.users[0].initial is not None
    assert first.users[0].initial.scheduled_count == 2
    assert first.users[0].jobs_run == 1
    assert env.evaluated(user_id) == 3
    assert second.users[0].jobs_run == 1
    assert third.users[0].jobs_run == 1
    assert len(env.operational.matching_jobs.list_all()) == 3


def test_stop_request_ends_the_cycle_after_the_current_step(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    env = _Env(reference_time, rules)
    env.stop_after_sources = True
    second = _Connector("fonte-b", ["2"])

    result = env.runner(
        [
            env.source("fonte-a", _runtime("fonte-a", _Connector("fonte-a", ["1"]), "a")),
            env.source("fonte-b", _runtime("fonte-b", second, "b")),
        ]
    ).run_cycle()

    assert result.stopped_early
    assert len(result.sources) == 1
    assert second.calls == 0
    assert result.users == ()


def test_loop_honours_max_cycles_and_a_preset_stop(
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    env = _Env(reference_time, rules)
    runner = env.runner([])
    seen: list[object] = []
    stopped = threading.Event()
    stopped.set()

    cycles = FeedWorkerLoop(
        runner, interval_seconds=0, stop_event=threading.Event(), max_cycles=2, on_cycle=seen.append
    ).run()
    none = FeedWorkerLoop(runner, interval_seconds=0, stop_event=stopped, max_cycles=2).run()

    assert cycles == 2
    assert len(seen) == 2
    assert none == 0

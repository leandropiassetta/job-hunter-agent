"""Automatic feed over PostgreSQL without network (ADR-0027)."""

from __future__ import annotations

import asyncio
import threading
import time
from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import httpx
import pytest
from alembic import command
from alembic.config import Config
from pydantic import AnyHttpUrl
from sqlalchemy import Engine, text
from sqlalchemy.exc import IntegrityError

from job_hunter.application.catalog import CatalogService, MarkPublicJobAbsentCommand
from job_hunter.application.catalog_errors import CatalogPersistenceError
from job_hunter.application.dashboard import DashboardFilters
from job_hunter.application.feed import InitialMatchingCandidate, InitialMatchingCursor
from job_hunter.application.matching import EvaluateOpportunityCommand, MatchingService
from job_hunter.application.matching_invalidation import MatchingInvalidationService
from job_hunter.application.matching_operations import (
    ClaimMatchReevaluationCommand,
    CompleteMatchReevaluationCommand,
    MatchReevaluationOperationsService,
)
from job_hunter.application.matching_worker import InitialMatchingScheduler
from job_hunter.application.operational_errors import OperationalLeaseLostError
from job_hunter.application.operations import (
    ClaimSourceSyncCommand,
    RetainSourceBatchCommand,
    SourceOperationsService,
)
from job_hunter.application.profile import ProfileService
from job_hunter.application.public_sources import (
    PublicCollectionBatch,
    PublicCollectionError,
    PublicJobRecord,
    PublicSourceSyncService,
)
from job_hunter.application.source_worker import (
    PublicSourceJobWorker,
    PublicSourceScheduler,
    SourceWorkerRunStatus,
)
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
from job_hunter.infrastructure.database import (
    SqlAlchemyCatalogUnitOfWorkFactory,
    SqlAlchemyMatchingUnitOfWorkFactory,
    SqlAlchemyOperationalUnitOfWorkFactory,
    SqlAlchemyProfileUnitOfWorkFactory,
)
from job_hunter.infrastructure.database.catalog_uow import SqlAlchemyCatalogUnitOfWork
from job_hunter.infrastructure.database.dashboard_query import SqlAlchemyDashboardQueryRepository
from job_hunter.infrastructure.database.feed_query import PostgreSQLFeedQuery
from job_hunter.infrastructure.feed_runtime import (
    build_feed_cycle_runner,
    configured_feed_sources,
    greenhouse_feed_sources,
)
from job_hunter.infrastructure.local_job_import import build_local_manual_job_import
from job_hunter.infrastructure.local_profile_import import build_local_profile_import

pytestmark = pytest.mark.postgresql

_OPERATIONS = MatchingOperationsConfig(
    scan_batch_size=50,
    max_attempts=2,
    base_backoff_seconds=10,
    max_backoff_seconds=60,
    jitter_seconds=0,
    lease_seconds=60,
)
_SOURCE_TOML = """
schema_version = 1
source_id = "greenhouse-empresa-ficticia"
enabled = true
board_token = "empresa-ficticia"
company_name = "Empresa Ficticia"
access_approved = true
policy_documentation_url = "https://developers.greenhouse.io/job-board.html"
policy_reviewed_at = 2026-07-28
timeout_seconds = 5.0
max_response_bytes = 65536
max_jobs = 50

[monitoring]
poll_interval_seconds = 60
cache_ttl_seconds = 0
max_attempts = 2
base_backoff_seconds = 10
max_backoff_seconds = 60
jitter_seconds = 0
lease_seconds = 60
"""


def _import_user(engine: Engine, recorded_at: datetime, user_id: UUID | None = None) -> UUID:
    command = build_local_profile_import(
        Path("config/profile_import.example.toml"),
        allowed_root=Path("config"),
        recorded_at=recorded_at,
    )
    if user_id is not None:
        command = command.model_copy(update={"user_id": user_id})
    ProfileService(SqlAlchemyProfileUnitOfWorkFactory(engine)).import_profile(command)
    return command.user_id


def _greenhouse_job(job_id: int) -> dict[str, Any]:
    return {
        "id": job_id,
        "title": f"Backend Engineer Ficticio {job_id}",
        "absolute_url": f"https://jobs.example.test/jobs/{job_id}",
        "location": {"name": "Remote - Brazil"},
        "content": "<p>Vaga inteiramente ficticia com Python e PostgreSQL.</p>",
        "language": "pt-BR",
        "updated_at": "2026-07-20T10:00:00-03:00",
    }


class _Clock:
    def __init__(self, value: datetime) -> None:
        self.value = value

    def __call__(self) -> datetime:
        return self.value


def test_new_jobs_reach_the_feed_and_absence_is_reevaluated_without_commands(
    postgresql_engine: Engine,
    reference_time: datetime,
    rules: BusinessRules,
    tmp_path: Path,
) -> None:
    user_id = _import_user(postgresql_engine, reference_time)
    source_path = tmp_path / "greenhouse.toml"
    source_path.write_text(_SOURCE_TOML, encoding="utf-8")
    listed = [101, 102]
    requests: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(str(request.url))
        return httpx.Response(200, json={"jobs": [_greenhouse_job(job) for job in listed]})

    clock = _Clock(reference_time + timedelta(minutes=5))
    runner = build_feed_cycle_runner(
        postgresql_engine,
        config=FeedWorkerConfig(cycle_interval_seconds=10),
        rules=rules,
        matching_operations=_OPERATIONS,
        sources=greenhouse_feed_sources(
            [source_path], allowed_root=tmp_path, transport=httpx.MockTransport(handle)
        ),
        worker_id="feed-worker-ficticio",
        clock=clock,
    )
    dashboard = SqlAlchemyDashboardQueryRepository(postgresql_engine)

    first = runner.run_cycle()
    page = dashboard.list_opportunities(user_id, filters=DashboardFilters(), cursor=None, limit=10)

    assert [item.error_code for item in first.sources] == [None]
    assert first.users[0].evaluations_created == 2
    assert len(page.items) == 2
    assert all(item.analysis_status is MatchAnalysisStatus.COMPLETED for item in page.items)
    assert all(item.overall_score is not None for item in page.items)

    listed.remove(102)
    clock.value += timedelta(minutes=2)
    second = runner.run_cycle()

    assert len(requests) == 2
    assert second.sources[0].run is not None
    assert second.sources[0].run.absent_count == 1
    assert second.users[0].reevaluation is not None
    assert second.users[0].reevaluation.scheduled_count == 1
    assert second.users[0].evaluations_created == 1
    page = dashboard.list_opportunities(user_id, filters=DashboardFilters(), cursor=None, limit=10)
    absent = next(item for item in page.items if item.title.endswith("102"))
    assert absent.availability is JobAvailability.POSSIBLY_CLOSED
    detail = dashboard.get_opportunity(user_id, absent.opportunity_id)
    assert detail is not None
    assert detail.opportunity.human_review_required
    assert "The job availability has not been confirmed." in detail.review_reasons


def _public_record(original_id: str, availability: JobAvailability) -> PublicJobRecord:
    digest = format(int(original_id), "064x")
    return PublicJobRecord(
        original_id=original_id,
        original_url=AnyHttpUrl(f"https://jobs.example.test/jobs/{original_id}"),
        payload_sha256=digest,
        artifact_sha256=digest,
        content=SourcePostingContent(
            availability=availability,
            title=f"Vaga Ficticia {original_id}",
            company="Empresa Ficticia",
            work_mode=WorkMode.REMOTE,
            description="Descricao publica ficticia.",
        ),
    )


def _public_batch(
    retrieved_at: datetime,
    records: tuple[PublicJobRecord, ...],
    *,
    errors: tuple[PublicCollectionError, ...] = (),
    cached: bool = False,
) -> PublicCollectionBatch:
    return PublicCollectionBatch(
        source_id="fonte-ficticia",
        retrieved_at=retrieved_at,
        source_reference="https://boards-api.greenhouse.io/v1/boards/ficticia/jobs",
        ingestion_method=SourceAccessMethod.OFFICIAL_API,
        adapter_version="ficticio-1",
        schema_version="1",
        response_sha256="e" * 64,
        total_reported=len(records) + len(errors),
        served_from_cache=cached,
        cache_stored_at=retrieved_at if cached else None,
        complete_listing=True,
        records=records,
        errors=errors,
    )


def test_absence_is_persisted_once_and_identified_errors_protect_postings(
    postgresql_engine: Engine,
    reference_time: datetime,
) -> None:
    factory = SqlAlchemyCatalogUnitOfWorkFactory(postgresql_engine)
    sync = PublicSourceSyncService(_NoConnector(), CatalogService(factory))
    open_ = JobAvailability.OPEN
    sync.import_batch(
        _public_batch(reference_time, (_public_record("101", open_), _public_record("102", open_)))
    )
    error = PublicCollectionError(original_id="102", code="invalid_source_record", message="x")
    later = reference_time + timedelta(hours=1)

    protected = sync.import_batch(
        _public_batch(later, (_public_record("101", open_),), errors=(error,))
    )
    complete = _public_batch(later + timedelta(minutes=1), (_public_record("101", open_),))
    marked = sync.import_batch(complete)
    replayed = sync.import_batch(
        complete.model_copy(update={"served_from_cache": True, "cache_stored_at": later})
    )

    assert protected.absent_count == 0
    assert marked.absent_count == 1
    assert replayed.absent_count == 0
    with factory() as unit_of_work:
        assert isinstance(unit_of_work, SqlAlchemyCatalogUnitOfWork)
        posting = unit_of_work.catalog.get_posting_by_identity(
            CatalogScope.shared(), "fonte-ficticia", "102"
        )
        assert posting is not None
        history = unit_of_work.catalog.list_observations(
            CatalogScope.shared(), posting.source_posting_id
        )
    assert posting.availability is JobAvailability.POSSIBLY_CLOSED
    assert posting.last_confirmed_open_at == reference_time
    assert [item.content.availability for item in history] == [
        JobAvailability.OPEN,
        JobAvailability.POSSIBLY_CLOSED,
    ]


class _NoConnector:
    async def collect(self, *, retrieved_at: datetime) -> PublicCollectionBatch:
        raise AssertionError("never collects")


class _Fixed:
    def __init__(self, candidates: list[InitialMatchingCandidate]) -> None:
        self._candidates = candidates

    def list_feed_users(self, *, after_user_id: UUID | None, limit: int) -> list[UUID]:
        raise NotImplementedError

    def list_initial_matching_candidates(
        self, user_id: UUID, *, after: InitialMatchingCursor | None, limit: int
    ) -> list[InitialMatchingCandidate]:
        return self._candidates[:limit]


def test_candidate_query_applies_visibility_availability_and_active_jobs(
    postgresql_engine: Engine,
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    user_a = _import_user(postgresql_engine, reference_time)
    user_b = _import_user(
        postgresql_engine, reference_time, UUID("00000000-0000-4000-8000-0000000000b2")
    )
    catalog = CatalogService(SqlAlchemyCatalogUnitOfWorkFactory(postgresql_engine))
    sync = PublicSourceSyncService(_NoConnector(), catalog)
    open_ = JobAvailability.OPEN
    ids: dict[str, UUID] = {}
    for index, (name, availability) in enumerate(
        [
            ("s1", open_),
            ("closed", JobAvailability.CLOSED),
            ("active", open_),
            ("failed", open_),
            ("evaluated", open_),
        ]
    ):
        result = sync.import_batch(
            _public_batch(
                reference_time + timedelta(minutes=index),
                (_public_record(str(201 + index), availability),),
            ).model_copy(update={"source_id": f"fonte-{name}"})
        )
        ids[name] = result.outcomes[0].opportunity_id
    private = catalog.import_manual_job(
        build_local_manual_job_import(
            Path("config/manual_job_import.example.toml"),
            allowed_root=Path("config"),
            recorded_at=reference_time + timedelta(minutes=10),
        )
    )
    ids["private_a"] = private.opportunity.opportunity_id
    assert private.opportunity.scope == CatalogScope.private(user_a)

    matching_factory = SqlAlchemyMatchingUnitOfWorkFactory(postgresql_engine)
    operational = SqlAlchemyOperationalUnitOfWorkFactory(postgresql_engine)
    operations = MatchReevaluationOperationsService(operational)

    def schedule(name: str) -> None:
        candidate = InitialMatchingCandidate(
            opportunity_id=ids[name],
            opportunity_scope=CatalogScope.shared(),
            updated_at=reference_time,
        )
        InitialMatchingScheduler(
            _Fixed([candidate]),
            MatchingInvalidationService(matching_factory),
            MatchingService(matching_factory),
            operations,
            _OPERATIONS,
        ).schedule_user(user_id=user_a, rules=rules, inspected_at=reference_time, quota=1)

    schedule("failed")
    claimed = operations.claim(
        ClaimMatchReevaluationCommand(
            worker_id="worker-ficticio", claimed_at=reference_time, user_id=user_a
        )
    )
    assert claimed is not None
    operations.complete(
        CompleteMatchReevaluationCommand(
            job_id=claimed.job.job_id,
            attempt_id=claimed.attempt.attempt_id,
            worker_id="worker-ficticio",
            finished_at=reference_time,
            error_code="matching_reference",
            error_message="Falha ficticia.",
        )
    )
    schedule("active")
    MatchingService(matching_factory).evaluate_opportunity(
        EvaluateOpportunityCommand(
            evaluation_request_id=UUID(int=7),
            user_id=user_a,
            opportunity_id=ids["evaluated"],
            opportunity_scope=CatalogScope.shared(),
            evaluated_at=reference_time,
            rules=rules,
        )
    )
    query = PostgreSQLFeedQuery(postgresql_engine)

    for_a = query.list_initial_matching_candidates(user_a, after=None, limit=10)
    for_b = query.list_initial_matching_candidates(user_b, after=None, limit=10)
    first = query.list_initial_matching_candidates(user_a, after=None, limit=1)
    rest = query.list_initial_matching_candidates(user_a, after=first[0].cursor, limit=10)

    names = {value: key for key, value in ids.items()}
    assert [names[item.opportunity_id] for item in for_a] == ["private_a", "failed", "s1"]
    assert for_a[0].opportunity_scope == CatalogScope.private(user_a)
    assert [names[item.opportunity_id] for item in for_b] == [
        "evaluated",
        "failed",
        "active",
        "s1",
    ]
    assert first == for_a[:1]
    assert rest == for_a[1:]
    assert query.list_feed_users(after_user_id=None, limit=10) == [user_a, user_b]
    assert query.list_feed_users(after_user_id=user_a, limit=10) == [user_b]
    assert query.list_feed_users(after_user_id=None, limit=1) == [user_a]


@pytest.fixture
def migrations(postgresql_engine: Engine) -> Iterator[Config]:
    config = Config(str(Path("alembic.ini")))
    config.set_main_option(
        "sqlalchemy.url", postgresql_engine.url.render_as_string(hide_password=False)
    )
    try:
        yield config
    finally:
        command.upgrade(config, "head")


def _initial_job(engine: Engine, reference_time: datetime, rules: BusinessRules) -> UUID:
    user_id = _import_user(engine, reference_time)
    job = CatalogService(SqlAlchemyCatalogUnitOfWorkFactory(engine)).import_manual_job(
        build_local_manual_job_import(
            Path("config/manual_job_import.example.toml"),
            allowed_root=Path("config"),
            recorded_at=reference_time,
        )
    )
    factory = SqlAlchemyMatchingUnitOfWorkFactory(engine)
    InitialMatchingScheduler(
        _Fixed(
            [
                InitialMatchingCandidate(
                    opportunity_id=job.opportunity.opportunity_id,
                    opportunity_scope=job.opportunity.scope,
                    updated_at=reference_time,
                )
            ]
        ),
        MatchingInvalidationService(factory),
        MatchingService(factory),
        MatchReevaluationOperationsService(SqlAlchemyOperationalUnitOfWorkFactory(engine)),
        _OPERATIONS,
    ).schedule_user(user_id=user_id, rules=rules, inspected_at=reference_time, quota=1)
    with engine.connect() as connection:
        return UUID(
            str(
                connection.execute(
                    text("SELECT job_id FROM matching_reevaluation_jobs")
                ).scalar_one()
            )
        )


def test_initial_job_shape_is_enforced_and_downgrade_is_guarded(
    postgresql_engine: Engine,
    migrations: Config,
    reference_time: datetime,
    rules: BusinessRules,
) -> None:
    job_id = _initial_job(postgresql_engine, reference_time, rules)

    with pytest.raises(IntegrityError), postgresql_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE matching_reevaluation_jobs "
                "SET causes = '[\"resume_version_changed\"]'::jsonb WHERE job_id = :job_id"
            ),
            {"job_id": job_id},
        )
    with pytest.raises(RuntimeError, match="no data was changed"):
        command.downgrade(migrations, "20261202_0009")

    with postgresql_engine.connect() as connection:
        remaining = connection.execute(
            text("SELECT causes, previous_evaluation_id FROM matching_reevaluation_jobs")
        ).one()
        revision = connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
    assert remaining == (["not_evaluated"], None)
    assert revision == "20261202_0012"

    with postgresql_engine.begin() as connection:
        connection.execute(text("TRUNCATE TABLE matching_reevaluation_jobs CASCADE"))
    command.downgrade(migrations, "20261202_0009")
    with postgresql_engine.connect() as connection:
        nullable = connection.execute(
            text(
                "SELECT is_nullable FROM information_schema.columns "
                "WHERE table_name = 'matching_reevaluation_jobs' "
                "AND column_name = 'previous_evaluation_id'"
            )
        ).scalar_one()
    assert nullable == "NO"


class _FlakyAbsenceCatalog(CatalogService):
    def __init__(self, engine: Engine) -> None:
        super().__init__(SqlAlchemyCatalogUnitOfWorkFactory(engine))
        self.failures = 1

    def mark_public_job_absent(self, command: MarkPublicJobAbsentCommand) -> bool:
        if self.failures:
            self.failures -= 1
            raise CatalogPersistenceError("falha transitoria ficticia")
        return super().mark_public_job_absent(command)


def test_retry_replays_the_retained_listing_with_the_cache_disabled(
    postgresql_engine: Engine,
    migrations: Config,
    reference_time: datetime,
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "greenhouse.toml"
    source_path.write_text(_SOURCE_TOML, encoding="utf-8")
    listed = [101, 102]
    calls: list[int] = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(200, json={"jobs": [_greenhouse_job(job) for job in listed]})

    (source,) = greenhouse_feed_sources(
        [source_path], allowed_root=tmp_path, transport=httpx.MockTransport(handle)
    )
    runtime = source.load()
    assert runtime.cache_ttl_seconds == 0
    operations = SourceOperationsService(SqlAlchemyOperationalUnitOfWorkFactory(postgresql_engine))
    clock = _Clock(reference_time)
    PublicSourceScheduler(operations).schedule(runtime, scheduled_at=clock.value)
    asyncio.run(
        PublicSourceJobWorker(
            operations,
            CatalogService(SqlAlchemyCatalogUnitOfWorkFactory(postgresql_engine)),
            runtime,
            clock=clock,
        ).run_once(worker_id="worker-ficticio")
    )
    listed.remove(102)
    clock.value += timedelta(minutes=2)
    listed_at = clock.value
    PublicSourceScheduler(operations).schedule(runtime, scheduled_at=clock.value)
    worker = PublicSourceJobWorker(
        operations, _FlakyAbsenceCatalog(postgresql_engine), runtime, clock=clock
    )

    failed = asyncio.run(worker.run_once(worker_id="worker-ficticio"))
    with pytest.raises(RuntimeError, match="no data was changed"):
        command.downgrade(migrations, "20261202_0010")
    listed.append(102)  # a new remote query would now see the posting again
    clock.value += timedelta(seconds=30)
    retried = asyncio.run(worker.run_once(worker_id="worker-ficticio"))

    assert failed.status is SourceWorkerRunStatus.RETRY_SCHEDULED
    assert retried.status is SourceWorkerRunStatus.SUCCEEDED
    assert retried.served_from_cache
    assert not retried.remote_requested
    assert retried.absent_count == 1
    assert len(calls) == 2
    with SqlAlchemyCatalogUnitOfWorkFactory(postgresql_engine)() as unit_of_work:
        posting = unit_of_work.catalog.get_posting_by_identity(
            CatalogScope.shared(), "greenhouse-empresa-ficticia", "102"
        )
    assert posting is not None
    assert posting.availability is JobAvailability.POSSIBLY_CLOSED
    assert posting.last_observed_at == listed_at
    with postgresql_engine.connect() as connection:
        retained = connection.execute(
            text("SELECT count(*) FROM source_sync_retained_batches")
        ).scalar_one()
    assert retained == 0


def test_late_retention_waits_for_terminal_recovery_and_never_writes(
    postgresql_engine: Engine,
    reference_time: datetime,
    tmp_path: Path,
) -> None:
    source_path = tmp_path / "greenhouse.toml"
    source_path.write_text(_SOURCE_TOML, encoding="utf-8")
    (source,) = greenhouse_feed_sources(
        [source_path],
        allowed_root=tmp_path,
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json={"jobs": [_greenhouse_job(101)]})
        ),
    )
    runtime = replace(source.load(), max_attempts=1)
    operations = SourceOperationsService(SqlAlchemyOperationalUnitOfWorkFactory(postgresql_engine))
    PublicSourceScheduler(operations).schedule(runtime, scheduled_at=reference_time)
    claimed = operations.claim(
        ClaimSourceSyncCommand(
            source_id=runtime.source_id, worker_id="worker-a", claimed_at=reference_time
        )
    )
    assert claimed is not None
    listing = asyncio.run(runtime.connector.collect(retrieved_at=reference_time))
    outcome: list[BaseException | None] = []

    def late_retention() -> None:
        try:
            operations.retain_batch(
                RetainSourceBatchCommand(
                    job_id=claimed.job.job_id,
                    attempt_id=claimed.attempt.attempt_id,
                    worker_id="worker-a",
                    retained_at=reference_time + timedelta(seconds=1),
                    batch=listing,
                )
            )
            outcome.append(None)
        except BaseException as error:  # noqa: BLE001 - asserted below
            outcome.append(error)

    with postgresql_engine.connect() as holder:
        transaction = holder.begin()
        holder.execute(
            text("SELECT 1 FROM source_sync_jobs WHERE job_id = :job_id FOR UPDATE"),
            {"job_id": claimed.job.job_id},
        )
        thread = threading.Thread(target=late_retention)
        thread.start()
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            with postgresql_engine.connect() as probe:
                waiting = probe.execute(
                    text(
                        "SELECT count(*) FROM pg_stat_activity "
                        "WHERE wait_event_type = 'Lock' AND datname = current_database()"
                    )
                ).scalar_one()
            if waiting:
                break
            time.sleep(0.05)
        assert waiting, "the late retention must wait for the job lock"
        # What recovery does under the same lock: the job becomes terminal and
        # its retained listing is discarded.
        holder.execute(
            text(
                "UPDATE source_sync_jobs SET status = 'failed', lease_owner = NULL, "
                "leased_until = NULL, active_attempt_id = NULL, completed_at = :at, "
                "updated_at = :at, last_error_code = 'lease_expired' WHERE job_id = :job_id"
            ),
            {"job_id": claimed.job.job_id, "at": reference_time + timedelta(seconds=61)},
        )
        holder.execute(
            text("DELETE FROM source_sync_retained_batches WHERE job_id = :job_id"),
            {"job_id": claimed.job.job_id},
        )
        transaction.commit()
    thread.join(timeout=10)

    assert len(outcome) == 1
    assert isinstance(outcome[0], OperationalLeaseLostError)
    with postgresql_engine.connect() as connection:
        retained = connection.execute(
            text("SELECT count(*) FROM source_sync_retained_batches")
        ).scalar_one()
    assert retained == 0


_CURATED = """
schema_version = 1
revision = 1
reviewed_at = 2026-12-02

[[sources]]
connector = "greenhouse"
source_id = "greenhouse-ficticia"
enabled = true
access_approved = true
board_token = "empresa-gh"
company_name = "Empresa GH Ficticia"
policy_documentation_url = "https://developers.greenhouse.io/job-board.html"
policy_reviewed_at = 2026-12-02
[sources.monitoring]
poll_interval_seconds = 60
cache_ttl_seconds = 0

[[sources]]
connector = "lever"
source_id = "lever-ficticia"
enabled = true
access_approved = true
site = "empresa-lv"
company_name = "Empresa LV Ficticia"
policy_documentation_url = "https://github.com/lever/postings-api"
policy_reviewed_at = 2026-12-02
[sources.monitoring]
poll_interval_seconds = 60
cache_ttl_seconds = 0

[[sources]]
connector = "ashby"
source_id = "ashby-ficticia"
enabled = true
access_approved = true
job_board_name = "EmpresaAB"
company_name = "Empresa AB Ficticia"
policy_documentation_url = "https://developers.ashbyhq.com/docs/public-job-posting-api"
policy_reviewed_at = 2026-12-02
[sources.monitoring]
poll_interval_seconds = 60
cache_ttl_seconds = 0

[[sources]]
connector = "workday"
source_id = "conector-desconhecido"
"""


def test_curated_list_feeds_all_three_connectors_and_isolates_failures(
    postgresql_engine: Engine,
    reference_time: datetime,
    rules: BusinessRules,
    tmp_path: Path,
) -> None:
    user_id = _import_user(postgresql_engine, reference_time)
    curated = tmp_path / "curated_sources.toml"
    curated.write_text(_CURATED, encoding="utf-8")
    lever_down = False

    def handle(request: httpx.Request) -> httpx.Response:
        host = request.url.host
        if host == "boards-api.greenhouse.io":
            return httpx.Response(200, json={"jobs": [_greenhouse_job(201)]})
        if host == "api.lever.co":
            if lever_down:
                return httpx.Response(503, headers={"content-type": "application/json"})
            return httpx.Response(
                200,
                json=[
                    {
                        "id": "lv-1",
                        "text": "Pessoa Desenvolvedora Python",
                        "hostedUrl": "https://jobs.lever.co/empresa-lv/lv-1",
                        "categories": {"location": "Remote - Brazil"},
                        "workplaceType": "remote",
                        "description": "<p>Vaga ficticia com Python.</p>",
                    }
                ],
            )
        if host == "api.ashbyhq.com":
            return httpx.Response(
                200,
                json={
                    "apiVersion": "1",
                    "jobs": [
                        {
                            "title": "Pessoa Engenheira de Dados",
                            "jobUrl": "https://jobs.ashbyhq.com/EmpresaAB/ab-1",
                            "location": "Remote - Brazil",
                            "workplaceType": "Remote",
                            "descriptionHtml": "<p>Vaga ficticia com dados.</p>",
                            "isListed": True,
                        }
                    ],
                },
            )
        raise AssertionError(f"unexpected host {host}")

    clock = _Clock(reference_time + timedelta(minutes=5))
    config = FeedWorkerConfig(schema_version=2, curated_sources=curated, cycle_interval_seconds=10)
    runner = build_feed_cycle_runner(
        postgresql_engine,
        config=config,
        rules=rules,
        matching_operations=_OPERATIONS,
        sources=configured_feed_sources(
            config, allowed_root=tmp_path, transport=httpx.MockTransport(handle)
        ),
        worker_id="feed-worker-ficticio",
        clock=clock,
    )
    dashboard = SqlAlchemyDashboardQueryRepository(postgresql_engine)

    first = runner.run_cycle()
    lever_down = True
    clock.value += timedelta(minutes=2)
    second = runner.run_cycle()

    assert [item.error_code for item in first.sources] == [
        None,
        None,
        None,
        "invalid_source_config",
    ]
    assert [item.source_id for item in first.sources[:3]] == [
        "greenhouse-ficticia",
        "lever-ficticia",
        "ashby-ficticia",
    ]
    assert first.users[0].evaluations_created == 3
    page = dashboard.list_opportunities(user_id, filters=DashboardFilters(), cursor=None, limit=10)
    assert {item.source_id for item in page.items} == {
        "greenhouse-ficticia",
        "lever-ficticia",
        "ashby-ficticia",
    }
    assert all(item.analysis_status is MatchAnalysisStatus.COMPLETED for item in page.items)
    assert [item.error_code for item in second.sources] == [
        None,
        "http_status",
        None,
        "invalid_source_config",
    ]
    page = dashboard.list_opportunities(user_id, filters=DashboardFilters(), cursor=None, limit=10)
    assert {item.availability for item in page.items} == {JobAvailability.OPEN}

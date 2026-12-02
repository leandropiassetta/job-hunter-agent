"""Local CLI for the deterministic mock pipeline."""

import asyncio
import json
import os
import signal
import socket
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated
from uuid import UUID, uuid4

import typer
import uvicorn

from job_hunter.api import create_app
from job_hunter.api.settings import ApiSettings, AuthenticationMode
from job_hunter.application.catalog import CatalogService
from job_hunter.application.feed_worker import FeedCycleResult, FeedWorkerLoop
from job_hunter.application.identity import BindExternalIdentityCommand, IdentityService
from job_hunter.application.identity_errors import IdentityError
from job_hunter.application.matching import (
    EvaluateOpportunityCommand,
    MatchingService,
)
from job_hunter.application.matching_invalidation import MatchingInvalidationService
from job_hunter.application.matching_operations import (
    MatchReevaluationOperationsService,
)
from job_hunter.application.matching_worker import (
    MatchingReevaluationScheduler,
    MatchingReevaluationWorker,
    MatchingWorkerRunStatus,
)
from job_hunter.application.mock_pipeline import run_mock_pipeline
from job_hunter.application.operations import SourceOperationsService
from job_hunter.application.profile import ProfileService
from job_hunter.application.public_sources import (
    PublicSourceConnectorError,
    PublicSourceSyncService,
)
from job_hunter.application.source_discovery import SourceDiscoveryService
from job_hunter.application.source_worker import (
    PublicSourceJobWorker,
    PublicSourceScheduler,
    SourceWorkerRunStatus,
)
from job_hunter.collectors.greenhouse import GreenhouseJobBoardConnector
from job_hunter.collectors.mock import build_fictitious_candidate, build_mock_collectors
from job_hunter.config.environment import environment_value
from job_hunter.config.loader import (
    load_business_rules,
    load_candidate_profile,
    load_feed_worker_config,
    load_matching_operations,
    load_source_registry,
)
from job_hunter.discovery.factory import known_sources_from_config
from job_hunter.discovery.mock import build_mock_discovery_strategies
from job_hunter.discovery.repository import InMemorySourceDiscoveryStore
from job_hunter.infrastructure.database import (
    SqlAlchemyCatalogUnitOfWorkFactory,
    SqlAlchemyIdentityUnitOfWorkFactory,
    SqlAlchemyMatchingUnitOfWorkFactory,
    SqlAlchemyOperationalUnitOfWorkFactory,
    SqlAlchemyProfileUnitOfWorkFactory,
    create_database_engine,
)
from job_hunter.infrastructure.deployment_preflight import (
    DeploymentPreflightError,
    PrivateDeploymentPreflightCommand,
    PrivateDeploymentPreflightVerifier,
)
from job_hunter.infrastructure.feed_runtime import (
    build_feed_cycle_runner,
    greenhouse_feed_sources,
)
from job_hunter.infrastructure.greenhouse_runtime import build_greenhouse_runtime
from job_hunter.infrastructure.local_greenhouse_source import load_local_greenhouse_source
from job_hunter.infrastructure.local_job_import import build_local_manual_job_import
from job_hunter.infrastructure.local_oidc_identity import (
    LocalOidcSubjectError,
    load_local_oidc_subject,
)
from job_hunter.infrastructure.local_profile_import import (
    LocalProfileImportError,
    build_local_profile_import,
)
from job_hunter.reports.csv_report import render_csv_report
from job_hunter.reports.discovery import render_discovery_markdown
from job_hunter.reports.markdown import render_markdown_report
from job_hunter.reports.matching import render_matching_markdown
from job_hunter.reports.writer import write_report

app = typer.Typer(
    name="job-hunter",
    help="Deterministic local tools for the Job Hunter Agent.",
    no_args_is_help=True,
)


@app.callback()
def main() -> None:
    """Expose deterministic Job Hunter Agent commands."""


def _emit_operational_event(event: str, **fields: object) -> None:
    typer.echo(
        json.dumps(
            {"event": event, **fields},
            ensure_ascii=True,
            separators=(",", ":"),
            sort_keys=True,
        )
    )


def _required_database_url() -> str:
    try:
        database_url = environment_value("JOB_HUNTER_DATABASE_URL", required=True)
    except ValueError as error:
        raise typer.BadParameter(str(error)) from error
    assert database_url is not None
    return database_url


@app.command("mock-report")
def mock_report(
    rules_path: Annotated[
        Path,
        typer.Option("--rules", help="Validated business-rules TOML file."),
    ] = Path("config/business_rules.example.toml"),
    profile_path: Annotated[
        Path | None,
        typer.Option(
            "--profile",
            help="Optional local candidate TOML. A fictitious profile is used by default.",
        ),
    ] = None,
    markdown_output: Annotated[
        Path,
        typer.Option("--markdown", help="Destination for the Markdown report."),
    ] = Path("reports/generated/mock_jobs.md"),
    csv_output: Annotated[
        Path,
        typer.Option("--csv", help="Destination for the CSV report."),
    ] = Path("reports/generated/mock_jobs.csv"),
) -> None:
    """Generate Markdown and CSV reports from two fictitious sources."""
    reference_time = datetime.now(UTC)
    rules = load_business_rules(rules_path)
    candidate = (
        load_candidate_profile(profile_path)
        if profile_path is not None
        else build_fictitious_candidate()
    )
    collectors = build_mock_collectors(reference_time)
    result = asyncio.run(
        run_mock_pipeline(
            collectors,
            candidate,
            rules,
            reference_time=reference_time,
        )
    )
    write_report(
        markdown_output,
        render_markdown_report(
            result.jobs,
            candidate,
            rules,
            generated_at=reference_time,
        ),
    )
    write_report(csv_output, render_csv_report(result.jobs))
    typer.echo(f"Markdown: {markdown_output}")
    typer.echo(f"CSV: {csv_output}")
    typer.echo(f"Consolidated jobs: {len(result.jobs)}")


@app.command("mock-discovery-report")
def mock_discovery_report(
    sources_path: Annotated[
        Path,
        typer.Option("--sources", help="Validated source-registry TOML file."),
    ] = Path("config/sources.example.toml"),
    markdown_output: Annotated[
        Path,
        typer.Option("--markdown", help="Destination for the Markdown report."),
    ] = Path("reports/generated/mock_source_discovery.md"),
) -> None:
    """Generate a source-discovery report without network access."""
    reference_time = datetime.now(UTC)
    config = load_source_registry(sources_path)
    store = InMemorySourceDiscoveryStore(known_sources_from_config(config))
    result = asyncio.run(
        SourceDiscoveryService(store, config).run(
            build_mock_discovery_strategies(reference_time),
            reference_time=reference_time,
        )
    )
    write_report(
        markdown_output,
        render_discovery_markdown(result, config),
    )
    known_matches = sum(decision.known_source_id is not None for decision in result.decisions)
    typer.echo(f"Markdown: {markdown_output}")
    typer.echo(f"Candidates: {len(result.candidates)}")
    typer.echo(f"Proposals: {len(result.proposals)}")
    typer.echo(f"Known-source matches: {known_matches}")


@app.command("local-match")
def local_match(
    profile_path: Annotated[
        Path,
        typer.Option("--profile", help="Private Profile TOML inside the allowed root."),
    ] = Path("config/local/profile.toml"),
    job_path: Annotated[
        Path,
        typer.Option("--job", help="Private manual-job TOML inside the allowed root."),
    ] = Path("config/local/job.toml"),
    allowed_root: Annotated[
        Path,
        typer.Option(
            "--allowed-root",
            help="Directory boundary for private local input files.",
        ),
    ] = Path("config/local"),
    rules_path: Annotated[
        Path,
        typer.Option("--rules", help="Validated deterministic business-rules TOML."),
    ] = Path("config/business_rules.example.toml"),
    markdown_output: Annotated[
        Path,
        typer.Option("--markdown", help="Ignored local Markdown result."),
    ] = Path("reports/generated/local_match.md"),
    evaluation_request_id: Annotated[
        UUID | None,
        typer.Option(
            "--request-id",
            help="Reuse this UUID to retry the same evaluation idempotently.",
        ),
    ] = None,
) -> None:
    """Import private local inputs, evaluate one opportunity and persist the result."""

    database_url = _required_database_url()

    recorded_at = datetime.now(UTC)
    profile_command = build_local_profile_import(
        profile_path,
        allowed_root=allowed_root,
        recorded_at=recorded_at,
    )
    job_command = build_local_manual_job_import(
        job_path,
        allowed_root=allowed_root,
        recorded_at=recorded_at,
    )
    if profile_command.user_id != job_command.user_id:
        raise typer.BadParameter("profile and job files must reference the same user_id")

    engine = create_database_engine(database_url)
    try:
        profile_result = ProfileService(SqlAlchemyProfileUnitOfWorkFactory(engine)).import_profile(
            profile_command
        )
        job_result = CatalogService(SqlAlchemyCatalogUnitOfWorkFactory(engine)).import_manual_job(
            job_command
        )
        request_id = evaluation_request_id or uuid4()
        result = MatchingService(SqlAlchemyMatchingUnitOfWorkFactory(engine)).evaluate_opportunity(
            EvaluateOpportunityCommand(
                evaluation_request_id=request_id,
                user_id=profile_result.user.user_id,
                opportunity_id=job_result.opportunity.opportunity_id,
                opportunity_scope=job_result.opportunity.scope,
                evaluated_at=recorded_at,
                rules=load_business_rules(rules_path),
            )
        )
        write_report(
            markdown_output,
            render_matching_markdown(result.evaluation, job_result.observation),
        )
    finally:
        engine.dispose()

    typer.echo(f"Markdown: {markdown_output}")
    typer.echo(f"Request ID: {result.evaluation.evaluation_request_id}")
    typer.echo(f"Evaluation ID: {result.evaluation.evaluation_id}")
    typer.echo(f"Score: {result.evaluation.overall_score:.2f}/100")
    typer.echo(f"Recommendation: {result.evaluation.recommendation.value}")
    typer.echo(f"Created: {'yes' if result.created else 'no'}")


@app.command("import-profile")
def import_profile(
    actor: Annotated[
        str,
        typer.Option(
            "--actor",
            help="Auditable operator identifier recorded with new profile versions.",
        ),
    ],
    profile_path: Annotated[
        Path,
        typer.Option("--profile", help="Private Profile TOML inside the allowed root."),
    ] = Path("config/local/profile.toml"),
    allowed_root: Annotated[
        Path,
        typer.Option(
            "--allowed-root",
            help="Directory boundary for private local input files.",
        ),
    ] = Path("config/local"),
) -> None:
    """Import a canonical private Profile without creating a job or match."""

    database_url = _required_database_url()
    try:
        command = build_local_profile_import(
            profile_path,
            allowed_root=allowed_root,
            recorded_at=datetime.now(UTC),
            actor=actor,
        )
    except LocalProfileImportError as error:
        raise typer.BadParameter(str(error)) from error

    engine = create_database_engine(database_url)
    try:
        result = ProfileService(SqlAlchemyProfileUnitOfWorkFactory(engine)).import_profile(command)
    finally:
        engine.dispose()

    _emit_operational_event(
        "profile_import_completed",
        preference_created=result.preference_created,
        preference_version_id=str(result.preference_version.preference_version_id),
        resume_created=result.resume_created,
        resume_version_id=str(result.resume_version.resume_version_id),
        user_id=str(result.user.user_id),
    )


@app.command("bind-oidc-identity")
def bind_oidc_identity(
    user_id: Annotated[
        UUID,
        typer.Option("--user-id", help="Existing canonical user UUID."),
    ],
    issuer: Annotated[
        str,
        typer.Option("--issuer", help="Exact HTTPS issuer advertised by the IdP."),
    ],
    actor: Annotated[
        str,
        typer.Option("--actor", help="Auditable operator identifier."),
    ],
    subject_file: Annotated[
        Path,
        typer.Option(
            "--subject-file",
            help="Private one-line OIDC subject file inside the allowed root.",
        ),
    ] = Path("config/local/oidc_subject.txt"),
    allowed_root: Annotated[
        Path,
        typer.Option(
            "--allowed-root",
            help="Directory boundary for the private OIDC subject file.",
        ),
    ] = Path("config/local"),
) -> None:
    """Bind one known OIDC subject to an existing user without opening registration."""

    database_url = _required_database_url()
    try:
        subject = load_local_oidc_subject(subject_file, allowed_root=allowed_root)
    except LocalOidcSubjectError as error:
        raise typer.BadParameter(str(error)) from error

    engine = create_database_engine(database_url)
    try:
        try:
            binding = IdentityService(SqlAlchemyIdentityUnitOfWorkFactory(engine)).bind_identity(
                BindExternalIdentityCommand(
                    user_id=user_id,
                    issuer=issuer,
                    subject=subject,
                    recorded_at=datetime.now(UTC),
                    actor=actor,
                )
            )
        except IdentityError as error:
            raise typer.BadParameter(str(error)) from error
    finally:
        engine.dispose()

    _emit_operational_event(
        "oidc_identity_binding_confirmed",
        identity_id=str(binding.identity_id),
        issuer=binding.issuer,
        user_id=str(binding.user_id),
    )


@app.command("preflight-private-deployment")
def preflight_private_deployment(
    public_base_url: Annotated[
        str,
        typer.Option("--public-base-url", help="Published HTTPS origin without a path."),
    ],
    authorization_host: Annotated[
        str,
        typer.Option(
            "--authorization-host",
            help="Exact host expected in the OIDC authorization redirect.",
        ),
    ],
    timeout_seconds: Annotated[
        float,
        typer.Option("--timeout-seconds", min=1.0, max=30.0),
    ] = 10.0,
) -> None:
    """Verify non-authenticated HTTPS and OIDC initiation contracts."""

    try:
        command = PrivateDeploymentPreflightCommand(
            public_base_url=public_base_url,
            expected_authorization_host=authorization_host,
            timeout_seconds=timeout_seconds,
        )
        result = PrivateDeploymentPreflightVerifier().verify(command)
    except DeploymentPreflightError as error:
        _emit_operational_event(
            "private_deployment_preflight_failed",
            error_code=error.code,
        )
        raise typer.Exit(code=1) from error
    except ValueError as error:
        raise typer.BadParameter(str(error)) from error

    _emit_operational_event(
        "private_deployment_preflight_completed",
        **result.model_dump(mode="json"),
    )


@app.command("export-openapi")
def export_openapi(
    output: Annotated[
        Path,
        typer.Option("--output", help="File that receives the OpenAPI document."),
    ] = Path("frontend/openapi.json"),
) -> None:
    """Write the OpenAPI document used to generate the dashboard contracts."""
    from job_hunter.api.openapi_export import render_openapi

    output.write_text(render_openapi(), encoding="ascii")
    typer.echo(f"OpenAPI written to {output}")


@app.command("serve")
def serve(
    port: Annotated[
        int,
        typer.Option("--port", min=1, max=65535, help="Local dashboard port."),
    ] = 8000,
    host: Annotated[
        str | None,
        typer.Option(
            "--host",
            help="Bind host. Defaults to loopback locally and all interfaces in OIDC mode.",
        ),
    ] = None,
) -> None:
    """Run the authenticated dashboard with the configured authentication mode."""
    settings = ApiSettings.from_environment()
    bind_host = host or (
        "127.0.0.1" if settings.authentication_mode is AuthenticationMode.LOCAL else "0.0.0.0"
    )
    uvicorn.run(
        create_app(settings),
        host=bind_host,
        port=port,
        access_log=False,
    )


@app.command("sync-greenhouse")
def sync_greenhouse(
    source_path: Annotated[
        Path,
        typer.Option(
            "--source",
            help="Reviewed Greenhouse source TOML inside the allowed root.",
        ),
    ] = Path("config/local/greenhouse.toml"),
    allowed_root: Annotated[
        Path,
        typer.Option(
            "--allowed-root",
            help="Directory boundary for local source configuration.",
        ),
    ] = Path("config/local"),
) -> None:
    """Synchronize one approved public Greenhouse board into the shared catalog."""

    database_url = _required_database_url()

    try:
        source_config = load_local_greenhouse_source(
            source_path,
            allowed_root=allowed_root,
        )
        engine = create_database_engine(database_url)
        try:
            result = asyncio.run(
                PublicSourceSyncService(
                    GreenhouseJobBoardConnector(source_config),
                    CatalogService(SqlAlchemyCatalogUnitOfWorkFactory(engine)),
                ).synchronize(retrieved_at=datetime.now(UTC))
            )
        finally:
            engine.dispose()
    except PublicSourceConnectorError as connector_error:
        typer.echo(f"Synchronization failed: {connector_error}", err=True)
        raise typer.Exit(code=1) from connector_error

    typer.echo(f"Source: {result.source_id}")
    typer.echo(f"Remote jobs: {result.total_reported}")
    typer.echo(f"Created: {result.created_count}")
    typer.echo(f"Updated: {result.updated_count}")
    typer.echo(f"Unchanged: {result.unchanged_count}")
    typer.echo(f"Absent: {result.absent_count}")
    typer.echo(f"Errors: {len(result.all_errors)}")
    typer.echo(f"Response SHA-256: {result.response_sha256}")
    for collection_error in result.all_errors:
        identity = collection_error.original_id or "unknown"
        typer.echo(
            f"Error [{identity}/{collection_error.code}]: {collection_error.message}",
            err=True,
        )
    if result.all_errors:
        raise typer.Exit(code=2)


@app.command("schedule-greenhouse")
def schedule_greenhouse(
    source_path: Annotated[
        Path,
        typer.Option(
            "--source",
            help="Reviewed Greenhouse source TOML inside the allowed root.",
        ),
    ] = Path("config/local/greenhouse.toml"),
    allowed_root: Annotated[
        Path,
        typer.Option(
            "--allowed-root",
            help="Directory boundary for local source configuration.",
        ),
    ] = Path("config/local"),
) -> None:
    """Run one scheduler tick for an approved Greenhouse source."""

    database_url = _required_database_url()

    try:
        source_config = load_local_greenhouse_source(
            source_path,
            allowed_root=allowed_root,
        )
        runtime = build_greenhouse_runtime(source_config)
    except PublicSourceConnectorError as connector_error:
        _emit_operational_event(
            "source_schedule_rejected",
            error_code=connector_error.code,
            source_id=getattr(locals().get("source_config"), "source_id", None),
        )
        raise typer.Exit(code=1) from connector_error

    engine = create_database_engine(database_url)
    try:
        operations = SourceOperationsService(SqlAlchemyOperationalUnitOfWorkFactory(engine))
        now = datetime.now(UTC)
        purged_cache_entries = operations.purge_expired_cache(now)
        result = PublicSourceScheduler(operations).schedule(
            runtime,
            scheduled_at=now,
        )
    finally:
        engine.dispose()

    _emit_operational_event(
        "source_sync_scheduled",
        created=result.created,
        due=result.due,
        job_id=str(result.job.job_id) if result.job is not None else None,
        purged_cache_entries=purged_cache_entries,
        source_id=runtime.source_id,
    )


@app.command("run-greenhouse-worker")
def run_greenhouse_worker(
    source_path: Annotated[
        Path,
        typer.Option(
            "--source",
            help="Reviewed Greenhouse source TOML inside the allowed root.",
        ),
    ] = Path("config/local/greenhouse.toml"),
    allowed_root: Annotated[
        Path,
        typer.Option(
            "--allowed-root",
            help="Directory boundary for local source configuration.",
        ),
    ] = Path("config/local"),
    worker_id: Annotated[
        str | None,
        typer.Option(
            "--worker-id",
            help="Stable identity for this worker process.",
        ),
    ] = None,
) -> None:
    """Claim and execute at most one Greenhouse synchronization job."""

    database_url = _required_database_url()

    try:
        source_config = load_local_greenhouse_source(
            source_path,
            allowed_root=allowed_root,
        )
        runtime = build_greenhouse_runtime(source_config)
    except PublicSourceConnectorError as connector_error:
        _emit_operational_event(
            "source_worker_rejected",
            error_code=connector_error.code,
            source_id=getattr(locals().get("source_config"), "source_id", None),
        )
        raise typer.Exit(code=1) from connector_error

    effective_worker_id = worker_id or f"{socket.gethostname()}:{os.getpid()}"
    engine = create_database_engine(database_url)
    try:
        operations = SourceOperationsService(SqlAlchemyOperationalUnitOfWorkFactory(engine))
        result = asyncio.run(
            PublicSourceJobWorker(
                operations,
                CatalogService(SqlAlchemyCatalogUnitOfWorkFactory(engine)),
                runtime,
            ).run_once(worker_id=effective_worker_id)
        )
    finally:
        engine.dispose()

    _emit_operational_event(
        "source_worker_run",
        **result.model_dump(mode="json"),
    )
    if result.status is SourceWorkerRunStatus.FAILED:
        raise typer.Exit(code=1)


@app.command("schedule-matching-reevaluation")
def schedule_matching_reevaluation(
    user_id: Annotated[
        UUID,
        typer.Option(
            "--user-id",
            help="Explicit user boundary for existing matching relationships.",
        ),
    ],
    rules_path: Annotated[
        Path,
        typer.Option("--rules", help="Validated deterministic business-rules TOML."),
    ] = Path("config/business_rules.example.toml"),
    operations_path: Annotated[
        Path,
        typer.Option(
            "--operations",
            envvar="JOB_HUNTER_MATCHING_OPERATIONS_PATH",
            help="Validated matching worker settings TOML.",
        ),
    ] = Path("config/matching_operations.example.toml"),
    after_opportunity_id: Annotated[
        UUID | None,
        typer.Option(
            "--after-opportunity-id",
            help="Opportunity UUID cursor returned by the previous scheduler page.",
        ),
    ] = None,
) -> None:
    """Schedule stale existing matches for one explicit user and one page."""

    database_url = _required_database_url()
    engine = create_database_engine(database_url)
    try:
        result = MatchingReevaluationScheduler(
            MatchingInvalidationService(SqlAlchemyMatchingUnitOfWorkFactory(engine)),
            MatchReevaluationOperationsService(SqlAlchemyOperationalUnitOfWorkFactory(engine)),
            load_matching_operations(operations_path),
        ).schedule_user(
            user_id=user_id,
            rules=load_business_rules(rules_path),
            inspected_at=datetime.now(UTC),
            after_opportunity_id=after_opportunity_id,
        )
    finally:
        engine.dispose()

    _emit_operational_event(
        "matching_reevaluation_scheduled",
        **result.model_dump(mode="json"),
    )
    if result.errors:
        raise typer.Exit(code=2)


@app.command("run-matching-worker")
def run_matching_worker(
    user_id: Annotated[
        UUID,
        typer.Option(
            "--user-id",
            help="Explicit user boundary for the matching job claim.",
        ),
    ],
    rules_path: Annotated[
        Path,
        typer.Option("--rules", help="Validated deterministic business-rules TOML."),
    ] = Path("config/business_rules.example.toml"),
    worker_id: Annotated[
        str | None,
        typer.Option(
            "--worker-id",
            help="Stable identity for this worker process.",
        ),
    ] = None,
) -> None:
    """Claim and execute at most one deterministic matching re-evaluation."""

    database_url = _required_database_url()
    effective_worker_id = worker_id or f"{socket.gethostname()}:{os.getpid()}"
    engine = create_database_engine(database_url)
    try:
        matching_factory = SqlAlchemyMatchingUnitOfWorkFactory(engine)
        result = MatchingReevaluationWorker(
            MatchingInvalidationService(matching_factory),
            MatchingService(matching_factory),
            MatchReevaluationOperationsService(SqlAlchemyOperationalUnitOfWorkFactory(engine)),
            load_business_rules(rules_path),
        ).run_once(
            worker_id=effective_worker_id,
            user_id=user_id,
        )
    finally:
        engine.dispose()

    _emit_operational_event(
        "matching_reevaluation_worker_run",
        **result.model_dump(mode="json"),
    )
    if result.status is MatchingWorkerRunStatus.FAILED:
        raise typer.Exit(code=1)


@app.command("run-feed-worker")
def run_feed_worker(
    feed_path: Annotated[
        Path,
        typer.Option(
            "--feed",
            envvar="JOB_HUNTER_FEED_WORKER_PATH",
            help="Validated feed worker settings TOML listing approved sources.",
        ),
    ] = Path("config/local/feed_worker.toml"),
    allowed_root: Annotated[
        Path,
        typer.Option(
            "--allowed-root",
            help="Directory boundary for local source configuration.",
        ),
    ] = Path("config/local"),
    rules_path: Annotated[
        Path,
        typer.Option("--rules", help="Validated deterministic business-rules TOML."),
    ] = Path("config/business_rules.example.toml"),
    operations_path: Annotated[
        Path,
        typer.Option(
            "--operations",
            envvar="JOB_HUNTER_MATCHING_OPERATIONS_PATH",
            help="Validated matching worker settings TOML.",
        ),
    ] = Path("config/matching_operations.example.toml"),
    worker_id: Annotated[
        str | None,
        typer.Option("--worker-id", help="Stable identity for this worker process."),
    ] = None,
    max_cycles: Annotated[
        int | None,
        typer.Option("--max-cycles", min=1, help="Stop after this many cycles."),
    ] = None,
) -> None:
    """Synchronize approved sources and match every user until stopped (ADR-0027)."""

    database_url = _required_database_url()
    config = load_feed_worker_config(feed_path)
    rules = load_business_rules(rules_path)
    matching_operations = load_matching_operations(operations_path)
    effective_worker_id = worker_id or f"{socket.gethostname()}:{os.getpid()}"
    stop_event = threading.Event()

    def request_stop(signum: int, _frame: object) -> None:
        _emit_operational_event("feed_worker_stop_requested", signal=signum)
        stop_event.set()

    previous_handlers = {
        signum: signal.signal(signum, request_stop) for signum in (signal.SIGTERM, signal.SIGINT)
    }
    engine = create_database_engine(database_url)
    try:
        runner = build_feed_cycle_runner(
            engine,
            config=config,
            rules=rules,
            matching_operations=matching_operations,
            sources=greenhouse_feed_sources(
                config.greenhouse_sources,
                allowed_root=allowed_root,
            ),
            worker_id=effective_worker_id,
            should_stop=stop_event.is_set,
        )
        _emit_operational_event(
            "feed_worker_started",
            sources=len(config.greenhouse_sources),
            worker_id=effective_worker_id,
        )
        cycles = FeedWorkerLoop(
            runner,
            interval_seconds=config.cycle_interval_seconds,
            stop_event=stop_event,
            max_cycles=max_cycles,
            on_cycle=_emit_feed_cycle,
        ).run()
    finally:
        engine.dispose()
        for signum, handler in previous_handlers.items():
            signal.signal(signum, handler)
    _emit_operational_event("feed_worker_stopped", cycles=cycles)


def _emit_feed_cycle(result: FeedCycleResult) -> None:
    _emit_operational_event("feed_cycle_completed", **result.model_dump(mode="json"))


if __name__ == "__main__":
    app()

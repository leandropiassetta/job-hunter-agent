"""Local CLI for the deterministic mock pipeline."""

import asyncio
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

import typer

from job_hunter.application.mock_pipeline import run_mock_pipeline
from job_hunter.application.source_discovery import SourceDiscoveryService
from job_hunter.collectors.mock import build_fictitious_candidate, build_mock_collectors
from job_hunter.config.loader import (
    load_business_rules,
    load_candidate_profile,
    load_source_registry,
)
from job_hunter.discovery.factory import known_sources_from_config
from job_hunter.discovery.mock import build_mock_discovery_strategies
from job_hunter.discovery.repository import InMemorySourceDiscoveryStore
from job_hunter.reports.csv_report import render_csv_report
from job_hunter.reports.discovery import render_discovery_markdown
from job_hunter.reports.markdown import render_markdown_report
from job_hunter.reports.writer import write_report

app = typer.Typer(
    name="job-hunter",
    help="Deterministic local tools for the Job Hunter Agent.",
    no_args_is_help=True,
)


@app.callback()
def main() -> None:
    """Expose deterministic Job Hunter Agent commands."""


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


if __name__ == "__main__":
    app()

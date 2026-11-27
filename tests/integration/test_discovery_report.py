"""Integration tests for source-discovery reporting and CLI."""

import asyncio
from datetime import datetime
from pathlib import Path

from typer.testing import CliRunner

from job_hunter.application.source_discovery import SourceDiscoveryService
from job_hunter.cli import app
from job_hunter.config.source_models import SourceRegistryConfig
from job_hunter.discovery.factory import known_sources_from_config
from job_hunter.discovery.mock import build_mock_discovery_strategies
from job_hunter.discovery.repository import InMemorySourceDiscoveryStore
from job_hunter.reports.discovery import render_discovery_markdown


def test_discovery_report_exposes_provenance_and_review_guards(
    reference_time: datetime,
    source_registry_config: SourceRegistryConfig,
) -> None:
    store = InMemorySourceDiscoveryStore(known_sources_from_config(source_registry_config))
    result = asyncio.run(
        SourceDiscoveryService(store, source_registry_config).run(
            build_mock_discovery_strategies(reference_time),
            reference_time=reference_time,
        )
    )

    report = render_discovery_markdown(result, source_registry_config)

    assert "Relatorio ficticio de descoberta de fontes" in report
    assert "talent-grid.example.test" in report
    assert "company.example.test/careers/talent-grid-reference" in report
    assert "Revisao humana obrigatoria: sim" in report
    assert "Aprovacao automatica: nao" in report
    assert "Habilitacao automatica: nao" in report
    assert "matched_known_source" in report
    assert "source-discovery.domain-and-evidence-v1" in report
    assert "origem=estrategia=official_company_links; evidencias=" in report


def test_report_keeps_origins_from_previous_runs(
    reference_time: datetime,
    source_registry_config: SourceRegistryConfig,
) -> None:
    store = InMemorySourceDiscoveryStore(known_sources_from_config(source_registry_config))
    service = SourceDiscoveryService(store, source_registry_config)
    search_strategy, official_strategy = build_mock_discovery_strategies(reference_time)

    asyncio.run(service.run([official_strategy], reference_time=reference_time))
    result = asyncio.run(
        service.run(
            [search_strategy],
            reference_time=reference_time,
        )
    )
    report = render_discovery_markdown(result, source_registry_config)

    assert "jobs-orbit.example.test" in report
    assert "company.example.test/careers/orbit-ats-fingerprint" in report


def test_discovery_cli_writes_markdown_report(tmp_path: Path) -> None:
    output_path = tmp_path / "source-discovery.md"

    result = CliRunner().invoke(
        app,
        [
            "mock-discovery-report",
            "--markdown",
            str(output_path),
        ],
    )

    assert result.exit_code == 0, result.output
    assert output_path.exists()
    assert "Candidates: 2" in result.output
    assert "Proposals: 2" in result.output
    assert "Known-source matches: 1" in result.output

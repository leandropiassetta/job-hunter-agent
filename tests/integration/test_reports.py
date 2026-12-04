"""Report and CLI integration tests."""

import csv
from datetime import datetime
from io import StringIO
from pathlib import Path

from typer.testing import CliRunner

from job_hunter.application.mock_pipeline import MockPipelineResult
from job_hunter.cli import app
from job_hunter.config.models import BusinessRules
from job_hunter.domain.models import CandidateProfileVersion
from job_hunter.reports.csv_report import render_csv_report
from job_hunter.reports.markdown import render_markdown_report


def test_markdown_report_exposes_reasons_sources_and_stack_gap(
    pipeline_result: MockPipelineResult,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> None:
    report = render_markdown_report(
        pipeline_result.jobs,
        candidate,
        rules,
        generated_at=reference_time,
    )

    assert "Relatorio ficticio" in report
    assert "Backend Software Engineer .NET" in report
    assert "Recomendada apesar de stack diferente: sim" in report
    assert "Motivos da pontuacao" in report
    assert "Feed Publico Ficticio" in report
    assert "evidencia(s) conflitante(s)" in report
    # ADR-0026: no interview model exists, so the indicator is never estimated.
    assert "Potencial de entrevista: nao estimado" in report
    assert "/100 (heuristica)" not in report


def test_csv_report_has_one_row_per_consolidated_job(
    pipeline_result: MockPipelineResult,
) -> None:
    rows = list(csv.DictReader(StringIO(render_csv_report(pipeline_result.jobs))))

    assert len(rows) == 5
    dotnet = next(row for row in rows if row["title"] == "Backend Software Engineer .NET")
    assert dotnet["recommended_despite_stack_difference"] == "True"
    assert "mock-official-careers" in dotnet["source_ids"]
    closed = next(row for row in rows if row["status"] == "expired")
    assert closed["recommendation"] == "closed"
    assert {row["interview_potential_heuristic"] for row in rows} == {""}


def test_cli_writes_both_reports(tmp_path: Path) -> None:
    markdown_path = tmp_path / "jobs.md"
    csv_path = tmp_path / "jobs.csv"
    result = CliRunner().invoke(
        app,
        [
            "mock-report",
            "--markdown",
            str(markdown_path),
            "--csv",
            str(csv_path),
        ],
    )

    assert result.exit_code == 0, result.output
    assert markdown_path.exists()
    assert csv_path.exists()
    assert "Consolidated jobs: 5" in result.output

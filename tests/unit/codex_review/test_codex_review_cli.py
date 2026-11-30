"""Command line interface: init and review with a fake Codex CLI."""

import json
from pathlib import Path
from typing import Any

import pytest
from tests.codex_review_support import HANDOFF, FakeCodex, ReviewRepo

from codex_review.__main__ import EXIT_CODES, main


def _init(repo: ReviewRepo, ledger: Path, *extra: str) -> int:
    return main(
        [
            "init",
            "--repo",
            str(repo.path),
            "--ledger",
            str(ledger),
            "--mission",
            "missao-ficticia",
            "--work-record",
            "docs/work/2026-11-30-ficticio.md",
            "--base",
            repo.base,
            "--authorization",
            "Autorizacao ficticia.",
            *extra,
        ]
    )


def _review(repo: ReviewRepo, ledger: Path, fake: FakeCodex, *extra: str) -> int:
    return main(
        [
            "review",
            "--repo",
            str(repo.path),
            "--ledger",
            str(ledger),
            "--mission",
            "missao-ficticia",
            "--base",
            repo.base,
            "--candidate",
            repo.candidate,
            "--handoff",
            HANDOFF,
            "--codex-bin",
            str(fake.executable),
            *extra,
        ]
    )


def _output(capsys: pytest.CaptureFixture[str]) -> dict[str, Any]:
    return dict(json.loads(capsys.readouterr().out))


def test_init_writes_the_header_from_arguments(
    review_repo: ReviewRepo, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ledger = tmp_path / "ledger.jsonl"

    code = _init(review_repo, ledger, "--max-calls", "6", "--prior-calls", "3")

    assert code == 0
    header = json.loads(ledger.read_text().splitlines()[0])
    assert header["repository"] == str(review_repo.path)
    assert header["prior_calls"] == 3
    assert header["policy"]["max_calls"] == 6
    assert _output(capsys)["status"] == "INITIALIZED"


def test_init_refuses_an_existing_ledger(
    review_repo: ReviewRepo, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ledger = tmp_path / "ledger.jsonl"
    _init(review_repo, ledger)
    capsys.readouterr()

    code = _init(review_repo, ledger)

    assert code == EXIT_CODES["LEDGER_REFUSED"]
    assert _output(capsys)["status"] == "LEDGER_REFUSED"


def test_init_refuses_an_unknown_base(
    review_repo: ReviewRepo, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(
        [
            "init",
            "--repo",
            str(review_repo.path),
            "--ledger",
            str(tmp_path / "ledger.jsonl"),
            "--mission",
            "missao-ficticia",
            "--work-record",
            "docs/work/x.md",
            "--base",
            "0" * 40,
            "--authorization",
            "Autorizacao ficticia.",
        ]
    )

    assert code == EXIT_CODES["CONTEXT_REFUSED"]
    assert not (tmp_path / "ledger.jsonl").exists()


def test_review_prints_the_outcome_and_maps_exit_codes(
    review_repo: ReviewRepo,
    fake_codex: FakeCodex,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ledger = tmp_path / "ledger.jsonl"
    _init(review_repo, ledger)
    capsys.readouterr()
    fake_codex.configure(
        response={
            "schema_version": "1.0",
            "base_sha": review_repo.base,
            "candidate_sha": review_repo.candidate,
            "verdict": "APPROVED",
            "summary": "Resumo ficticio.",
            "findings": [],
            "limitations": [],
        }
    )

    code = _review(review_repo, ledger, fake_codex)

    output = _output(capsys)
    assert code == 0
    assert output["status"] == "ACCEPTED" and output["verdict"] == "APPROVED"


def test_review_with_a_divergent_policy_is_refused(
    review_repo: ReviewRepo,
    fake_codex: FakeCodex,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ledger = tmp_path / "ledger.jsonl"
    _init(review_repo, ledger)
    capsys.readouterr()

    code = _review(review_repo, ledger, fake_codex, "--timeout", "600")

    assert code == EXIT_CODES["LEDGER_REFUSED"]
    assert "policy" in _output(capsys)["errors"][0]
    assert fake_codex.records() == []


def test_every_status_has_a_distinct_failure_code() -> None:
    assert EXIT_CODES["ACCEPTED"] == 0
    assert {status for status, code in EXIT_CODES.items() if code == 0} == {
        "ACCEPTED",
        "INITIALIZED",
    }
    assert 2 not in EXIT_CODES.values()


def test_init_refuses_a_ledger_inside_the_repository(
    review_repo: ReviewRepo, capsys: pytest.CaptureFixture[str]
) -> None:
    ledger = review_repo.path / "config" / "local" / "ledger.jsonl"

    code = _init(review_repo, ledger)

    assert code == EXIT_CODES["LEDGER_REFUSED"]
    assert "outside the repository" in _output(capsys)["errors"][0]
    assert not ledger.exists()

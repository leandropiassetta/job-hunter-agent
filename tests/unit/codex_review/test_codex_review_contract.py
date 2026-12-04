"""Deterministic validation of the Codex review contract 1.0."""

import copy
import json
from collections.abc import Callable
from typing import Any

import pytest

from codex_review.contract import (
    StrictJSONError,
    load_schema,
    parse_strict_json,
    validate_response,
)

BASE = "a1" * 20
CANDIDATE = "b2" * 20


def _finding(fid: str, severity: str) -> dict[str, Any]:
    return {
        "id": fid,
        "severity": severity,
        "file": "docs/exemplo.md",
        "line": 1,
        "description": "Descricao ficticia.",
        "evidence": "Evidencia ficticia.",
        "recommended_fix": "Correcao ficticia.",
    }


def _response(**overrides: Any) -> dict[str, Any]:
    document: dict[str, Any] = {
        "schema_version": "1.0",
        "base_sha": BASE,
        "candidate_sha": CANDIDATE,
        "verdict": "APPROVED",
        "summary": "Resumo ficticio.",
        "findings": [],
        "limitations": [],
    }
    document.update(overrides)
    return document


def _validate(raw: str) -> tuple[bool, tuple[str, ...]]:
    result = validate_response(raw, base_sha=BASE, candidate_sha=CANDIDATE)
    return result.accepted, result.errors


def _mutated(mutation: Callable[[dict[str, Any]], None]) -> str:
    document = copy.deepcopy(_response(findings=[_finding("F-1", "MINOR")]))
    mutation(document)
    return json.dumps(document)


def test_schema_matches_the_versioned_contract() -> None:
    schema = load_schema()

    assert schema["additionalProperties"] is False
    assert schema["required"] == [
        "schema_version",
        "base_sha",
        "candidate_sha",
        "verdict",
        "summary",
        "findings",
        "limitations",
    ]
    properties = schema["properties"]
    assert properties["schema_version"] == {"type": "string", "enum": ["1.0"]}
    assert properties["verdict"]["enum"] == ["APPROVED", "CHANGES_REQUESTED", "BLOCKED"]
    finding = properties["findings"]["items"]
    assert finding["additionalProperties"] is False
    assert finding["required"] == [
        "id",
        "severity",
        "file",
        "line",
        "description",
        "evidence",
        "recommended_fix",
    ]
    assert finding["properties"]["severity"]["enum"] == ["BLOCKING", "IMPORTANT", "MINOR"]
    assert finding["properties"]["line"] == {"type": ["integer", "null"]}
    assert properties["limitations"] == {"type": "array", "items": {"type": "string"}}


@pytest.mark.parametrize(
    "document",
    [
        _response(),
        _response(findings=[_finding("F-1", "MINOR")]),
        _response(verdict="CHANGES_REQUESTED", findings=[_finding("F-1", "IMPORTANT")]),
        _response(
            verdict="CHANGES_REQUESTED",
            findings=[_finding("F-1", "BLOCKING"), _finding("F-2", "MINOR")],
        ),
        _response(verdict="BLOCKED", limitations=["Sem acesso ficticio."]),
        _response(
            verdict="BLOCKED",
            limitations=["Sem acesso ficticio."],
            findings=[_finding("F-1", "BLOCKING")],
        ),
        _response(findings=[{**_finding("F-1", "MINOR"), "line": None}]),
    ],
    ids=[
        "approved-empty",
        "approved-minor",
        "changes-important",
        "changes-blocking-and-minor",
        "blocked-without-findings",
        "blocked-with-blocking",
        "line-null",
    ],
)
def test_accepts_coherent_responses(document: dict[str, Any]) -> None:
    accepted, errors = _validate(json.dumps(document))

    assert accepted, errors
    assert errors == ()


@pytest.mark.parametrize(
    ("raw", "expected_error"),
    [
        ('{"schema_version": "1.0", ', "invalid JSON"),
        ("", "invalid JSON"),
        ('{"verdict": "APPROVED", "verdict": "BLOCKED"}', "duplicate key"),
        (
            json.dumps(_response()).replace('"findings": []', '"findings": [NaN]'),
            "non-standard",
        ),
        ("[]", "expected type"),
        (_mutated(lambda d: d.pop("verdict")), "missing required field 'verdict'"),
        (_mutated(lambda d: d["findings"][0].pop("evidence")), "'evidence'"),
        (_mutated(lambda d: d.update(extra=True)), "unexpected field 'extra'"),
        (_mutated(lambda d: d["findings"][0].update(status="FIXED")), "unexpected field"),
        (_mutated(lambda d: d["findings"][0].update(line="1")), "expected type"),
        (_mutated(lambda d: d["findings"][0].update(line=True)), "expected type"),
        (_mutated(lambda d: d["findings"][0].update(line=1.0)), "expected type"),
        (_mutated(lambda d: d["findings"][0].update(line=0)), "line must be >= 1"),
        (_mutated(lambda d: d.update(schema_version="2.0")), "not in"),
        (_mutated(lambda d: d.update(verdict="LGTM")), "not in"),
        (_mutated(lambda d: d["findings"][0].update(severity="CRITICAL")), "not in"),
        (_mutated(lambda d: d.update(base_sha="0" * 40)), "base_sha"),
        (_mutated(lambda d: d.update(candidate_sha=CANDIDATE[:7])), "40-hex"),
        (_mutated(lambda d: d.update(candidate_sha=CANDIDATE.upper())), "40-hex"),
        (
            _mutated(lambda d: d.update(findings=[_finding("F-1", "MINOR")] * 2)),
            "duplicate finding ids",
        ),
        (_mutated(lambda d: d["findings"][0].update(id="  ")), "empty finding id"),
        (
            _mutated(lambda d: d.update(findings=[_finding("F-1", "BLOCKING")])),
            "APPROVED with BLOCKING/IMPORTANT",
        ),
        (
            _mutated(lambda d: d.update(findings=[_finding("F-1", "IMPORTANT")])),
            "APPROVED with BLOCKING/IMPORTANT",
        ),
        (
            _mutated(lambda d: d.update(verdict="CHANGES_REQUESTED", findings=[])),
            "CHANGES_REQUESTED without",
        ),
        (
            _mutated(lambda d: d.update(verdict="CHANGES_REQUESTED")),
            "CHANGES_REQUESTED without",
        ),
        (_mutated(lambda d: d.update(verdict="BLOCKED", limitations=[])), "BLOCKED without"),
        (
            _mutated(lambda d: d.update(verdict="BLOCKED", limitations=["   "])),
            "BLOCKED without",
        ),
    ],
    ids=[
        "truncated-json",
        "empty-file",
        "duplicate-key",
        "nan",
        "not-an-object",
        "missing-field",
        "missing-finding-field",
        "extra-field",
        "extra-finding-field",
        "line-string",
        "line-boolean",
        "line-float",
        "line-zero",
        "schema-version",
        "unknown-verdict",
        "unknown-severity",
        "wrong-base",
        "short-candidate",
        "uppercase-candidate",
        "duplicate-finding-id",
        "blank-finding-id",
        "approved-with-blocking",
        "approved-with-important",
        "changes-without-findings",
        "changes-with-only-minor",
        "blocked-without-limitations",
        "blocked-with-blank-limitation",
    ],
)
def test_rejects_invalid_or_incoherent_responses(raw: str, expected_error: str) -> None:
    accepted, errors = _validate(raw)

    assert not accepted
    assert any(expected_error in error for error in errors), errors


def test_duplicate_key_is_rejected_inside_nested_objects() -> None:
    finding = json.dumps(_finding("F-1", "MINOR"))
    raw = json.dumps(_response()).replace(
        '"findings": []', '"findings": [' + finding[:-1] + ', "id": "F-2"}]'
    )

    accepted, errors = _validate(raw)

    assert not accepted
    assert any("duplicate key 'id'" in error for error in errors), errors


@pytest.mark.parametrize("raw", ['{"a": 1e400}', '{"a": -1e400}', '{"a": [1e999]}'])
def test_strict_parser_rejects_non_finite_numbers(raw: str) -> None:
    with pytest.raises(StrictJSONError, match="non-finite"):
        parse_strict_json(raw)

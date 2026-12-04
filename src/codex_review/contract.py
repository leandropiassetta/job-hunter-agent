"""Strict parsing and deterministic validation of the review contract 1.0.

The JSON Schema file is the single source of truth for structure. This module
interprets only the keywords that schema uses and refuses any other keyword, so
a schema change cannot be silently ignored. Rules a schema cannot express are
checked afterwards. A valid response does not prove the review is correct.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from typing import Any, cast

SCHEMA_PATH = Path(__file__).with_name("review_contract.schema.json")
SHA_PATTERN = re.compile(r"^[0-9a-f]{40}$")
SEVERE = frozenset({"BLOCKING", "IMPORTANT"})
_SUPPORTED_KEYWORDS = frozenset(
    {
        "$schema",
        "title",
        "type",
        "enum",
        "required",
        "additionalProperties",
        "properties",
        "items",
    }
)


class StrictJSONError(ValueError):
    """Raised when a document is not strict JSON."""


@dataclass(frozen=True)
class ValidationResult:
    accepted: bool
    errors: tuple[str, ...]
    document: dict[str, Any] | None


def _reject_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    seen: dict[str, Any] = {}
    for key, value in pairs:
        if key in seen:
            raise StrictJSONError(f"duplicate key {key!r}")
        seen[key] = value
    return seen


def _reject_constant(name: str) -> Any:
    raise StrictJSONError(f"non-standard JSON constant {name}")


def _finite_float(text: str) -> float:
    value = float(text)
    if not math.isfinite(value):
        raise StrictJSONError(f"non-finite number {text}")
    return value


def parse_strict_json(raw: str) -> Any:
    """Parse JSON rejecting duplicate keys, NaN/Infinity and non-finite numbers."""
    try:
        return json.loads(
            raw,
            object_pairs_hook=_reject_duplicates,
            parse_constant=_reject_constant,
            parse_float=_finite_float,
        )
    except StrictJSONError:
        raise
    except ValueError as exc:
        raise StrictJSONError(f"invalid JSON: {exc}") from exc


@cache
def load_schema() -> dict[str, Any]:
    return cast(dict[str, Any], json.loads(SCHEMA_PATH.read_text(encoding="utf-8")))


def _type_matches(value: Any, expected: str) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "null":
        return value is None
    raise ValueError(f"unsupported schema type {expected!r}")


def check_schema(schema: dict[str, Any], value: Any, path: str = "$") -> list[str]:
    unknown = set(schema) - _SUPPORTED_KEYWORDS
    if unknown:
        raise ValueError(f"{path}: unsupported schema keywords {sorted(unknown)}")
    if "type" in schema:
        types = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_type_matches(value, expected) for expected in types):
            return [f"{path}: expected type {types}, got {type(value).__name__}"]
    errors: list[str] = []
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: value {value!r} not in {schema['enum']}")
    if isinstance(value, dict):
        properties: dict[str, Any] = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}: missing required field {key!r}")
        if schema.get("additionalProperties") is False:
            errors.extend(
                f"{path}: unexpected field {key!r}" for key in value if key not in properties
            )
        for key, subschema in properties.items():
            if key in value:
                errors.extend(check_schema(subschema, value[key], f"{path}.{key}"))
    if isinstance(value, list) and "items" in schema:
        for index, item in enumerate(value):
            errors.extend(check_schema(schema["items"], item, f"{path}[{index}]"))
    return errors


def check_semantics(document: dict[str, Any], base_sha: str, candidate_sha: str) -> list[str]:
    errors: list[str] = []
    for field, expected in (("base_sha", base_sha), ("candidate_sha", candidate_sha)):
        actual = document[field]
        if not SHA_PATTERN.match(actual):
            errors.append(f"$.{field}: not a full lowercase 40-hex SHA: {actual!r}")
        elif actual != expected:
            errors.append(f"$.{field}: {actual!r} != expected {expected!r}")

    findings: list[dict[str, Any]] = document["findings"]
    ids = [finding["id"] for finding in findings]
    if any(not finding_id.strip() for finding_id in ids):
        errors.append("$.findings: empty finding id")
    duplicates = sorted({finding_id for finding_id in ids if ids.count(finding_id) > 1})
    if duplicates:
        errors.append(f"$.findings: duplicate finding ids {duplicates}")
    for index, finding in enumerate(findings):
        line = finding["line"]
        if line is not None and line < 1:
            errors.append(f"$.findings[{index}].line: line must be >= 1, got {line}")

    severe = [finding["id"] for finding in findings if finding["severity"] in SEVERE]
    verdict = document["verdict"]
    if verdict == "BLOCKED":
        if not any(limitation.strip() for limitation in document["limitations"]):
            errors.append("$.verdict: BLOCKED without a non-empty limitation")
    elif verdict == "APPROVED" and severe:
        errors.append(f"$.verdict: APPROVED with BLOCKING/IMPORTANT findings {severe}")
    elif verdict == "CHANGES_REQUESTED" and not severe:
        errors.append("$.verdict: CHANGES_REQUESTED without any BLOCKING/IMPORTANT finding")
    return errors


def validate_response(raw: str, *, base_sha: str, candidate_sha: str) -> ValidationResult:
    """Validate a raw response against the schema and the semantic rules."""
    try:
        document = parse_strict_json(raw)
    except StrictJSONError as exc:
        return ValidationResult(False, (str(exc),), None)
    errors = check_schema(load_schema(), document)
    if errors:
        return ValidationResult(False, tuple(errors), None)
    typed = cast(dict[str, Any], document)
    errors = check_semantics(typed, base_sha, candidate_sha)
    return ValidationResult(not errors, tuple(errors), typed)

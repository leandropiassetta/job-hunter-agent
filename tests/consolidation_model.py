"""Independent reference model of the field consolidation of ADR-0026, decision 3.

Written from the ADR and the plan, without reading the implementation. Each
structured field looks at the current observation of every posting: when no
observation informs it the field is unknown; when every informed value is the
same after normalization the field takes the value written by the most recent
observation that informs it; when informed values differ the field is unknown
and its name is listed as a conflict. Text is compared after accent, case and
whitespace folding; enumerations by identity, with their ``unknown`` member
meaning not informed. Requirements and salary references are the union without
duplicates, from the most recent observation to the oldest; title, company and
description come from the most recent observation; the publication date is the
oldest one known.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import Enum

TEXT_FIELDS = ("country_code", "state_code", "city", "region", "job_language")
ENUM_FIELDS = ("work_mode", "contract_type", "seniority")
STRUCTURED_FIELDS = TEXT_FIELDS + ENUM_FIELDS


@dataclass(frozen=True)
class ModelObservation:
    observed_at: datetime
    title: str
    values: dict[str, object]
    requirements: tuple[str, ...] = ()
    published_at: datetime | None = None
    company: str = "Empresa Ficticia"
    description: str = "Descricao ficticia."
    salary_references: tuple[object, ...] = ()


@dataclass(frozen=True)
class ModelResult:
    values: dict[str, object | None]
    conflicts: frozenset[str]
    title: str
    company: str
    description: str
    requirements: tuple[str, ...]
    salary_references: tuple[object, ...]
    published_at: datetime | None


def _fold(value: str) -> str:
    stripped = "".join(
        character
        for character in unicodedata.normalize("NFKD", value)
        if not unicodedata.combining(character)
    )
    return " ".join(stripped.casefold().split())


def _informed(field: str, value: object) -> bool:
    if value is None:
        return False
    if field in ENUM_FIELDS:
        assert isinstance(value, Enum)
        return str(value.value) != "unknown"
    assert isinstance(value, str)
    return _fold(value) != ""


def _key(field: str, value: object) -> object:
    return value if field in ENUM_FIELDS else _fold(str(value))


def consolidate(observations: Sequence[ModelObservation]) -> ModelResult:
    newest_first = sorted(observations, key=lambda item: item.observed_at, reverse=True)
    values: dict[str, object | None] = {}
    conflicts: set[str] = set()
    for field in STRUCTURED_FIELDS:
        informed = [
            item.values.get(field)
            for item in newest_first
            if _informed(field, item.values.get(field))
        ]
        keys = {_key(field, value) for value in informed}
        if len(keys) == 1:
            values[field] = informed[0]
        else:
            values[field] = None
            if len(keys) > 1:
                conflicts.add(field)
    requirements: list[str] = []
    for item in newest_first:
        for requirement in item.requirements:
            if requirement.casefold() not in {value.casefold() for value in requirements}:
                requirements.append(requirement)
    salaries: list[object] = []
    for item in newest_first:
        for reference in item.salary_references:
            if not any(reference == kept for kept in salaries):
                salaries.append(reference)
    published = [item.published_at for item in newest_first if item.published_at is not None]
    return ModelResult(
        values=values,
        conflicts=frozenset(conflicts),
        title=newest_first[0].title,
        company=newest_first[0].company,
        description=newest_first[0].description,
        requirements=tuple(requirements),
        salary_references=tuple(salaries),
        published_at=min(published) if published else None,
    )

"""Bounded loader for the reviewed list of curated public sources (ADR-0028)."""

from __future__ import annotations

import tomllib
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
from pydantic import ValidationError

from job_hunter.application.feed_worker import FeedSource
from job_hunter.application.public_sources import PublicSourceConnectorError
from job_hunter.application.source_worker import PublicSourceRuntime
from job_hunter.config.loader import parse_toml_model
from job_hunter.config.public_source_models import CURATED_SOURCE_ENTRY, CuratedSourceEnvelope
from job_hunter.infrastructure.public_source_runtime import build_public_source_runtime

MAX_CURATED_SOURCES_BYTES = 256 * 1024


class CuratedSourcesError(PublicSourceConnectorError):
    """Raised when the curated list or one of its entries cannot be trusted."""


def load_local_curated_sources(path: Path, *, allowed_root: Path) -> CuratedSourceEnvelope:
    """Validate only the envelope; each entry is validated when it is loaded."""

    if path.suffix.casefold() != ".toml":
        raise _invalid("curated source list must be a TOML file")
    root = allowed_root.resolve()
    candidate = path.resolve()
    try:
        candidate.relative_to(root)
    except ValueError as error:
        raise _invalid("curated source list must remain inside the allowed root") from error
    try:
        with candidate.open("rb") as source:
            raw = source.read(MAX_CURATED_SOURCES_BYTES + 1)
    except OSError as error:
        raise _invalid("curated source list could not be read") from error
    if len(raw) > MAX_CURATED_SOURCES_BYTES:
        raise _invalid("curated source list exceeds the size limit")
    try:
        return parse_toml_model(raw, CuratedSourceEnvelope)
    except (UnicodeDecodeError, tomllib.TOMLDecodeError, ValidationError) as error:
        raise _invalid("curated source list envelope is invalid") from error


def curated_feed_sources(
    path: Path,
    *,
    allowed_root: Path,
    transport: httpx.AsyncBaseTransport | None = None,
) -> list[FeedSource]:
    """One isolated feed source per entry; a bad entry fails alone, without network."""

    try:
        envelope = load_local_curated_sources(path, allowed_root=allowed_root)
    except CuratedSourcesError as error:
        failure = error

        def invalid_list() -> PublicSourceRuntime:
            raise failure

        return [FeedSource(name=str(path), load=invalid_list)]
    identities = [_source_id(entry) for entry in envelope.sources]
    repeated = {item for item, count in Counter(identities).items() if item and count > 1}
    return [
        FeedSource(
            name=f"{path}#{index}:{identity or 'unknown'}",
            load=_entry_loader(entry, duplicated=identity in repeated, transport=transport),
        )
        for index, (entry, identity) in enumerate(zip(envelope.sources, identities, strict=True))
    ]


def _entry_loader(
    entry: dict[str, Any],
    *,
    duplicated: bool,
    transport: httpx.AsyncBaseTransport | None,
) -> Callable[[], PublicSourceRuntime]:
    def load() -> PublicSourceRuntime:
        if duplicated:
            raise CuratedSourcesError(
                "curated source id is listed more than once",
                code="duplicate_source_id",
            )
        try:
            config = CURATED_SOURCE_ENTRY.validate_python(entry)
        except ValidationError as error:
            raise CuratedSourcesError(
                "curated source entry is invalid",
                code="invalid_source_config",
            ) from error
        return build_public_source_runtime(config, transport=transport)

    return load


def _source_id(entry: dict[str, Any]) -> str | None:
    """The id as the schema will see it (``ConfigModel`` strips whitespace)."""

    value = entry.get("source_id")
    if not isinstance(value, str):
        return None
    return value.strip() or None


def _invalid(message: str) -> CuratedSourcesError:
    return CuratedSourcesError(message, code="curated_sources_invalid")

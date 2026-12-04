"""Curated source list isolated per entry and versioned feed config (ADR-0028)."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest
from pydantic import ValidationError

from job_hunter.application.public_sources import PublicSourceConnectorError
from job_hunter.config.feed_models import FeedWorkerConfig
from job_hunter.config.loader import load_feed_worker_config, load_greenhouse_source
from job_hunter.infrastructure.greenhouse_runtime import greenhouse_source_config_sha256
from job_hunter.infrastructure.local_curated_sources import (
    MAX_CURATED_SOURCES_BYTES,
    curated_feed_sources,
)

_ENVELOPE = "schema_version = 1\nrevision = 1\nreviewed_at = 2026-12-02\n"
_GREENHOUSE = """
[[sources]]
connector = "greenhouse"
source_id = "{source_id}"
enabled = true
access_approved = true
board_token = "empresa-ficticia"
company_name = "Empresa Ficticia"
policy_documentation_url = "https://developers.greenhouse.io/job-board.html"
policy_reviewed_at = 2026-12-02
"""


def _no_network() -> httpx.MockTransport:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise AssertionError("loading a curated entry never reaches the network")

    return httpx.MockTransport(refuse)


def _codes(path: Path, root: Path) -> list[str | None]:
    codes: list[str | None] = []
    for source in curated_feed_sources(path, allowed_root=root, transport=_no_network()):
        try:
            source.load()
        except PublicSourceConnectorError as error:
            codes.append(error.code)
        else:
            codes.append(None)
    return codes


def test_fictitious_example_lists_three_connectors_that_are_not_approved() -> None:
    path = Path("config/curated_sources.example.toml")

    assert _codes(path, Path("config")) == ["source_not_approved"] * 3


def test_each_entry_fails_alone_without_blocking_valid_entries(tmp_path: Path) -> None:
    path = tmp_path / "curated.toml"
    path.write_text(
        _ENVELOPE
        + _GREENHOUSE.format(source_id="greenhouse-valida")
        + '\n[[sources]]\nconnector = "greenhouse"\nsource_id = "sem-token"\n'
        + '\n[[sources]]\nconnector = "workday"\nsource_id = "conector-desconhecido"\n'
        + _GREENHOUSE.format(source_id="politica-externa").replace(
            "https://developers.greenhouse.io/job-board.html", "https://example.test/terms"
        )
        + _GREENHOUSE.format(source_id="desabilitada").replace(
            "enabled = true\naccess_approved = true", "enabled = false\naccess_approved = false"
        )
        + _GREENHOUSE.format(source_id="repetida")
        + _GREENHOUSE.format(source_id="repetida"),
        encoding="utf-8",
    )

    assert _codes(path, tmp_path) == [
        None,
        "invalid_source_config",
        "invalid_source_config",
        "invalid_source_config",
        "source_not_approved",
        "duplicate_source_id",
        "duplicate_source_id",
    ]


@pytest.mark.parametrize(
    "content",
    [
        "isto nao e toml = = =",
        _ENVELOPE + 'sources = "nao e lista"\n',
        "revision = 1\n",
        _ENVELOPE + "extra = 1\n",
    ],
    ids=["toml", "sources-type", "missing-fields", "extra-field"],
)
def test_invalid_envelope_becomes_a_single_source_error(tmp_path: Path, content: str) -> None:
    path = tmp_path / "curated.toml"
    path.write_text(content, encoding="utf-8")

    assert _codes(path, tmp_path) == ["curated_sources_invalid"]


def test_list_outside_the_root_or_too_large_is_rejected(tmp_path: Path) -> None:
    inside = tmp_path / "root"
    inside.mkdir()
    outside = tmp_path / "curated.toml"
    outside.write_text(_ENVELOPE, encoding="utf-8")
    large = inside / "large.toml"
    large.write_text(_ENVELOPE + "#" * MAX_CURATED_SOURCES_BYTES, encoding="utf-8")

    assert _codes(outside, inside) == ["curated_sources_invalid"]
    assert _codes(large, inside) == ["curated_sources_invalid"]


def test_feed_config_versions_keep_their_own_fields() -> None:
    legacy = FeedWorkerConfig.model_validate(
        {"schema_version": 1, "greenhouse_sources": ["config/local/greenhouse.toml"]}
    )
    current = FeedWorkerConfig.model_validate(
        {"schema_version": 2, "curated_sources": "config/local/curated_sources.toml"}
    )

    assert legacy.greenhouse_sources == [Path("config/local/greenhouse.toml")]
    assert current.curated_sources == Path("config/local/curated_sources.toml")
    assert load_feed_worker_config(Path("config/feed_worker.example.toml")).schema_version == 2
    for invalid in (
        {"schema_version": 1, "curated_sources": "x.toml"},
        {"schema_version": 2, "curated_sources": "x.toml", "greenhouse_sources": ["y.toml"]},
        {"schema_version": 2},
        {"schema_version": 3, "curated_sources": "x.toml"},
    ):
        with pytest.raises(ValidationError):
            FeedWorkerConfig.model_validate(invalid)


def test_greenhouse_configuration_hash_is_unchanged_by_the_connector_field() -> None:
    """Scheduled jobs and cache keys created before ADR-0028 stay valid."""

    config = load_greenhouse_source(Path("config/greenhouse_source.example.toml"))

    assert config.connector == "greenhouse"
    assert greenhouse_source_config_sha256(config) == (
        "116f68d96fbf9399d5c1fdd0d0d9ec38cf0ea3594abd957313586d78e804ca41"
    )


def test_equivalent_source_ids_are_all_duplicates(tmp_path: Path) -> None:
    """The schema strips whitespace, so " repetida " and "repetida" collide."""

    path = tmp_path / "curated.toml"
    path.write_text(
        _ENVELOPE
        + _GREENHOUSE.format(source_id="repetida")
        + _GREENHOUSE.format(source_id=" repetida ")
        + _GREENHOUSE.format(source_id="unica"),
        encoding="utf-8",
    )

    assert _codes(path, tmp_path) == ["duplicate_source_id", "duplicate_source_id", None]

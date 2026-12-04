"""Network-isolated contract tests for the Greenhouse Job Board adapter."""

import asyncio
from datetime import datetime
from typing import Any

import httpx
import pytest

from job_hunter.application.public_sources import PublicCollectionBatch, PublicSourceConnectorError
from job_hunter.collectors.greenhouse import GreenhouseJobBoardConnector
from job_hunter.config.greenhouse_models import GreenhouseSourceConfig
from job_hunter.domain.enums import ContractType, Seniority, WorkMode


def _config(**updates: Any) -> GreenhouseSourceConfig:
    values: dict[str, Any] = {
        "source_id": "greenhouse-empresa-ficticia",
        "enabled": True,
        "board_token": "empresa-ficticia",
        "company_name": "Empresa Ficticia",
        "access_approved": True,
        "policy_documentation_url": "https://developers.greenhouse.io/job-board.html",
        "policy_reviewed_at": "2026-07-28",
        "timeout_seconds": 5.0,
        "max_response_bytes": 4096,
        "max_jobs": 20,
    }
    values.update(updates)
    return GreenhouseSourceConfig.model_validate(values)


def _job(
    job_id: int,
    *,
    title: str = "Senior Backend Engineer",
    location: str = "Remote - Brazil",
    content: str = "<h2>Role</h2><p>Build reliable APIs.</p>",
) -> dict[str, Any]:
    return {
        "id": job_id,
        "title": title,
        "absolute_url": f"https://jobs.example.test/jobs/{job_id}",
        "location": {"name": location},
        "content": content,
        "language": "pt-BR",
        "updated_at": "2026-07-20T10:00:00-03:00",
    }


def _collect(
    handler: httpx.MockTransport,
    reference_time: datetime,
    *,
    config: GreenhouseSourceConfig | None = None,
) -> PublicCollectionBatch:
    connector = GreenhouseJobBoardConnector(config or _config(), transport=handler)
    return asyncio.run(connector.collect(retrieved_at=reference_time))


@pytest.mark.parametrize("location", ["Remote - Brazil", "Remoto Brasil"])
def test_connector_uses_fixed_read_only_endpoint_and_normalizes_conservatively(
    reference_time: datetime,
    location: str,
) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url == (
            "https://boards-api.greenhouse.io/v1/boards/empresa-ficticia/jobs?content=true"
        )
        assert "authorization" not in request.headers
        return httpx.Response(
            200,
            json={
                "jobs": [
                    _job(
                        101,
                        location=location,
                        content=(
                            "<style>hidden-style</style><h2>Role</h2>"
                            "<p>Build reliable APIs.</p><script>hidden-script</script>"
                        ),
                    )
                ]
            },
        )

    batch = _collect(httpx.MockTransport(handle), reference_time)

    assert batch.source_id == "greenhouse-empresa-ficticia"
    assert batch.total_reported == 1
    assert not batch.errors
    record = batch.records[0]
    assert record.original_id == "101"
    assert record.source_published_at is None
    assert record.content.description == "Role\nBuild reliable APIs."
    assert record.content.country_code == "BR"
    assert record.content.city is None
    assert record.content.state_code is None
    assert record.content.region == location
    assert record.content.work_mode is WorkMode.REMOTE
    assert record.content.seniority is Seniority.SENIOR
    assert record.content.contract_type is ContractType.UNKNOWN
    assert record.content.job_language == "pt-BR"
    assert record.content.requirements == ()
    assert record.artifact_sha256 != record.payload_sha256


def test_connector_parses_city_and_state_from_location_text(reference_time: datetime) -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200, json={"jobs": [_job(201, location="Florianópolis, SC")]}
        )
    )

    batch = _collect(transport, reference_time)

    content = batch.records[0].content
    assert content.city == "Florianópolis"
    assert content.state_code == "SC"
    assert content.country_code is None
    assert content.region == "Florianópolis, SC"
    assert batch.adapter_version == "greenhouse-job-board-4"
    assert batch.schema_version == "2"


def test_repeated_collection_keeps_payload_hashes_stable(reference_time: datetime) -> None:
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={"jobs": [_job(301)]}))

    first = _collect(transport, reference_time)
    second = _collect(transport, reference_time)

    assert first.records[0].payload_sha256 == second.records[0].payload_sha256


def test_invalid_record_is_isolated_and_does_not_hide_valid_jobs(
    reference_time: datetime,
) -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            json={
                "jobs": [
                    _job(101, title="Backend Engineer", location="Cidade Exemplo"),
                    {"id": 102, "title": "", "content": "<p>Invalid</p>"},
                ]
            },
        )
    )

    batch = _collect(transport, reference_time)

    assert batch.total_reported == 2
    assert [record.original_id for record in batch.records] == ["101"]
    assert batch.records[0].content.work_mode is WorkMode.UNKNOWN
    assert batch.records[0].content.seniority is Seniority.UNKNOWN
    assert len(batch.errors) == 1
    assert batch.errors[0].original_id == "102"
    assert batch.errors[0].code == "invalid_source_record"
    assert "Invalid" not in batch.errors[0].message


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (
            httpx.Response(
                302,
                headers={"location": "https://redirect.example.test/jobs"},
            ),
            "redirects are not followed",
        ),
        (
            httpx.Response(200, text="<html>not json</html>"),
            "response is not JSON",
        ),
        (
            httpx.Response(
                200,
                content=b"x" * 2048,
                headers={"content-type": "application/json"},
            ),
            "exceeds the size limit",
        ),
    ],
)
def test_untrusted_http_responses_fail_before_catalog_mutation(
    response: httpx.Response,
    message: str,
    reference_time: datetime,
) -> None:
    transport = httpx.MockTransport(lambda request: response)

    with pytest.raises(PublicSourceConnectorError, match=message):
        _collect(
            transport,
            reference_time,
            config=_config(max_response_bytes=1024),
        )


def test_network_failure_has_a_stable_connector_error(
    reference_time: datetime,
) -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("fictitious network failure", request=request)

    with pytest.raises(PublicSourceConnectorError, match="request failed") as captured:
        _collect(httpx.MockTransport(fail), reference_time)

    assert captured.value.code == "network_error"
    assert captured.value.retryable


@pytest.mark.parametrize(
    ("status_code", "retryable"),
    [
        (400, False),
        (404, False),
        (429, True),
        (500, True),
        (503, True),
    ],
)
def test_http_status_retry_classification_is_explicit(
    status_code: int,
    retryable: bool,
    reference_time: datetime,
) -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(
            status_code,
            headers={"content-type": "application/json"},
        )
    )

    with pytest.raises(PublicSourceConnectorError) as captured:
        _collect(transport, reference_time)

    assert captured.value.code == "http_status"
    assert captured.value.retryable is retryable


def test_board_listing_is_declared_complete(reference_time: datetime) -> None:
    """The Job Board API lists every published job of the board (ADR-0028)."""

    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={"jobs": [_job(1)]}))

    assert _collect(transport, reference_time).complete_listing

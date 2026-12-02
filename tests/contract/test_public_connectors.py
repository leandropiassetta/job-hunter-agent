"""Network-isolated contract battery shared by every public connector (ADR-0028)."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import httpx
import pytest

from job_hunter.application.public_sources import (
    PublicCollectionBatch,
    PublicSourceConnector,
    PublicSourceConnectorError,
)
from job_hunter.collectors.ashby import AshbyJobBoardConnector
from job_hunter.collectors.greenhouse import GreenhouseJobBoardConnector
from job_hunter.collectors.lever import LeverPostingsConnector
from job_hunter.config.greenhouse_models import GreenhouseSourceConfig
from job_hunter.config.public_source_models import AshbySourceConfig, LeverSourceConfig
from job_hunter.domain.enums import ContractType, JobAvailability, Seniority, WorkMode

_COMMON: dict[str, Any] = {
    "enabled": True,
    "company_name": "Empresa Ficticia",
    "access_approved": True,
    "policy_reviewed_at": "2026-12-02",
    "timeout_seconds": 5.0,
    "max_response_bytes": 4096,
    "max_jobs": 20,
}


@dataclass(frozen=True)
class _Kind:
    name: str
    host: str
    build: Callable[..., PublicSourceConnector]
    job: Callable[[int], dict[str, Any]]
    envelope: Callable[[list[Any]], Any]
    identity: Callable[[int], str]


def _greenhouse(transport: httpx.AsyncBaseTransport, **updates: Any) -> PublicSourceConnector:
    values = {
        **_COMMON,
        "source_id": "greenhouse-ficticia",
        "board_token": "empresa-ficticia",
        "policy_documentation_url": "https://developers.greenhouse.io/job-board.html",
        **updates,
    }
    return GreenhouseJobBoardConnector(
        GreenhouseSourceConfig.model_validate(values), transport=transport
    )


def _lever(transport: httpx.AsyncBaseTransport, **updates: Any) -> PublicSourceConnector:
    values = {
        **_COMMON,
        "connector": "lever",
        "source_id": "lever-ficticia",
        "site": "empresa-ficticia",
        "policy_documentation_url": "https://github.com/lever/postings-api",
        **updates,
    }
    return LeverPostingsConnector(LeverSourceConfig.model_validate(values), transport=transport)


def _ashby(transport: httpx.AsyncBaseTransport, **updates: Any) -> PublicSourceConnector:
    values = {
        **_COMMON,
        "connector": "ashby",
        "source_id": "ashby-ficticia",
        "job_board_name": "EmpresaFicticia",
        "policy_documentation_url": "https://developers.ashbyhq.com/docs/public-job-posting-api",
        **updates,
    }
    return AshbyJobBoardConnector(AshbySourceConfig.model_validate(values), transport=transport)


_HTML = "<h2>Vaga</h2><p>APIs ficticias.</p><script>oculto-script</script><style>oculto</style>"

KINDS = [
    _Kind(
        "greenhouse",
        "boards-api.greenhouse.io",
        _greenhouse,
        lambda n: {
            "id": n,
            "title": f"Senior Backend Engineer {n}",
            "absolute_url": f"https://jobs.example.test/jobs/{n}",
            "location": {"name": "Remote - Brazil"},
            "content": _HTML,
        },
        lambda jobs: {"jobs": jobs},
        str,
    ),
    _Kind(
        "lever",
        "api.lever.co",
        _lever,
        lambda n: {
            "id": f"lever-{n}",
            "text": f"Senior Backend Engineer {n}",
            "hostedUrl": f"https://jobs.lever.co/empresa-ficticia/lever-{n}",
            "categories": {"location": "Sao Paulo, SP"},
            "country": "BR",
            "workplaceType": "remote",
            "description": _HTML,
        },
        lambda jobs: jobs,
        lambda n: f"lever-{n}",
    ),
    _Kind(
        "ashby",
        "api.ashbyhq.com",
        _ashby,
        lambda n: {
            "title": f"Senior Backend Engineer {n}",
            "jobUrl": f"https://jobs.ashbyhq.com/EmpresaFicticia/vaga-{n}",
            "location": "Sao Paulo, SP",
            "workplaceType": "Remote",
            "employmentType": "FullTime",
            "descriptionHtml": _HTML,
            "isListed": True,
        },
        lambda jobs: {"apiVersion": "1", "jobs": jobs},
        lambda n: f"EmpresaFicticia/vaga-{n}",
    ),
]
_IDS = [kind.name for kind in KINDS]


def _collect(connector: PublicSourceConnector, at: datetime) -> PublicCollectionBatch:
    return asyncio.run(connector.collect(retrieved_at=at))


def _json(kind: _Kind, jobs: list[Any]) -> httpx.MockTransport:
    return httpx.MockTransport(lambda request: httpx.Response(200, json=kind.envelope(jobs)))


@pytest.mark.parametrize("kind", KINDS, ids=_IDS)
def test_fixed_read_only_request_and_conservative_normalization(
    kind: _Kind, reference_time: datetime
) -> None:
    requests: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=kind.envelope([kind.job(1)]))

    batch = _collect(kind.build(httpx.MockTransport(handle)), reference_time)

    assert {request.method for request in requests} == {"GET"}
    assert {request.url.host for request in requests} == {kind.host}
    assert all("authorization" not in request.headers for request in requests)
    assert all("cookie" not in request.headers for request in requests)
    (record,) = batch.records
    assert record.original_id == kind.identity(1)
    assert record.content.availability is JobAvailability.OPEN
    assert record.content.company == "Empresa Ficticia"
    assert record.content.seniority is Seniority.SENIOR
    assert "oculto" not in record.content.description
    assert "APIs ficticias." in record.content.description
    assert batch.errors == ()


@pytest.mark.parametrize("kind", KINDS, ids=_IDS)
def test_payload_hashes_are_stable(kind: _Kind, reference_time: datetime) -> None:
    first = _collect(kind.build(_json(kind, [kind.job(1)])), reference_time)
    second = _collect(kind.build(_json(kind, [kind.job(1)])), reference_time)

    assert first.records[0].payload_sha256 == second.records[0].payload_sha256
    assert first.response_sha256 == second.response_sha256


@pytest.mark.parametrize("kind", KINDS, ids=_IDS)
@pytest.mark.parametrize(
    ("response", "code"),
    [
        (httpx.Response(302, headers={"location": "https://desvio.example.test"}), "redirect"),
        (httpx.Response(200, text="<html>nao json</html>"), "unexpected_content_type"),
        (
            httpx.Response(200, content=b"x" * 5000, headers={"content-type": "application/json"}),
            "response_too_large",
        ),
        (
            httpx.Response(
                200,
                content=b"[]",
                headers={"content-type": "application/json", "content-length": "99999"},
            ),
            "response_too_large",
        ),
        (
            httpx.Response(200, content=b"{nao json", headers={"content-type": "application/json"}),
            "invalid_json",
        ),
    ],
)
def test_untrusted_responses_fail_without_a_batch(
    kind: _Kind, response: httpx.Response, code: str, reference_time: datetime
) -> None:
    with pytest.raises(PublicSourceConnectorError) as captured:
        _collect(kind.build(httpx.MockTransport(lambda request: response)), reference_time)

    assert captured.value.code.startswith(code)
    assert not captured.value.retryable


@pytest.mark.parametrize("kind", KINDS, ids=_IDS)
def test_wrong_envelope_is_rejected(kind: _Kind, reference_time: datetime) -> None:
    wrong = {"unexpected": []} if kind.name == "lever" else [kind.job(1)]

    with pytest.raises(PublicSourceConnectorError) as captured:
        _collect(
            kind.build(httpx.MockTransport(lambda request: httpx.Response(200, json=wrong))),
            reference_time,
        )

    assert captured.value.code == "invalid_envelope"


@pytest.mark.parametrize("kind", KINDS, ids=_IDS)
@pytest.mark.parametrize(
    ("status_code", "retryable"), [(400, False), (404, False), (429, True), (503, True)]
)
def test_http_status_retry_classification(
    kind: _Kind, status_code: int, retryable: bool, reference_time: datetime
) -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(status_code, headers={"content-type": "application/json"})
    )

    with pytest.raises(PublicSourceConnectorError) as captured:
        _collect(kind.build(transport), reference_time)

    assert captured.value.code == "http_status"
    assert captured.value.retryable is retryable


@pytest.mark.parametrize("kind", KINDS, ids=_IDS)
def test_network_failure_is_retryable(kind: _Kind, reference_time: datetime) -> None:
    def fail(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("falha ficticia", request=request)

    with pytest.raises(PublicSourceConnectorError) as captured:
        _collect(kind.build(httpx.MockTransport(fail)), reference_time)

    assert captured.value.code == "network_error"
    assert captured.value.retryable


@pytest.mark.parametrize("kind", KINDS, ids=_IDS)
def test_job_limit_is_enforced(kind: _Kind, reference_time: datetime) -> None:
    jobs = [kind.job(n) for n in range(1, 4)]

    with pytest.raises(PublicSourceConnectorError) as captured:
        _collect(
            kind.build(_json(kind, jobs), max_jobs=2, max_response_bytes=65536), reference_time
        )

    assert captured.value.code == "job_limit_exceeded"


@pytest.mark.parametrize("kind", KINDS, ids=_IDS)
def test_invalid_and_duplicate_records_are_isolated(kind: _Kind, reference_time: datetime) -> None:
    invalid = {**kind.job(2), "title": "", "text": ""}
    jobs = [kind.job(1), invalid]
    if kind.name != "lever":  # Lever rejects overlapping pages before records
        jobs.append(kind.job(1))

    batch = _collect(kind.build(_json(kind, jobs), max_response_bytes=65536), reference_time)

    assert [record.original_id for record in batch.records] == [kind.identity(1)]
    assert batch.total_reported == len(jobs)
    assert all(error.code == "invalid_source_record" for error in batch.errors)
    assert batch.errors[0].original_id == kind.identity(2)
    assert "Senior" not in batch.errors[0].message


@pytest.mark.parametrize("kind", KINDS, ids=_IDS)
def test_source_not_approved_never_reaches_the_network(
    kind: _Kind, reference_time: datetime
) -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise AssertionError("no request may be sent")

    with pytest.raises(PublicSourceConnectorError) as captured:
        _collect(
            kind.build(httpx.MockTransport(refuse), enabled=False, access_approved=False),
            reference_time,
        )

    assert captured.value.code == "source_not_approved"


@pytest.mark.parametrize(
    ("kind", "complete"),
    [(KINDS[0], True), (KINDS[1], False), (KINDS[2], True)],
    ids=_IDS,
)
def test_completeness_is_declared_only_by_documented_full_listings(
    kind: _Kind, complete: bool, reference_time: datetime
) -> None:
    assert _collect(kind.build(_json(kind, [kind.job(1)])), reference_time).complete_listing is (
        complete
    )


def test_lever_pages_until_a_short_page_and_never_claims_completeness(
    reference_time: datetime,
) -> None:
    kind = KINDS[1]
    jobs = [kind.job(n) for n in range(1, 6)]
    seen: list[tuple[str, str]] = []

    def handle(request: httpx.Request) -> httpx.Response:
        skip = int(request.url.params["skip"])
        limit = int(request.url.params["limit"])
        seen.append((request.url.params["skip"], request.url.params["limit"]))
        assert request.url.params["mode"] == "json"
        assert request.url.path == "/v0/postings/empresa-ficticia"
        return httpx.Response(200, json=jobs[skip : skip + limit])

    batch = _collect(
        kind.build(httpx.MockTransport(handle), page_size=2, max_response_bytes=65536),
        reference_time,
    )

    assert seen == [("0", "2"), ("2", "2"), ("4", "2")]
    assert [record.original_id for record in batch.records] == [
        kind.identity(n) for n in range(1, 6)
    ]
    assert batch.total_reported == 5
    assert not batch.complete_listing


def test_lever_overlapping_pages_reject_the_listing(reference_time: datetime) -> None:
    kind = KINDS[1]

    def handle(request: httpx.Request) -> httpx.Response:
        skip = int(request.url.params["skip"])
        return httpx.Response(200, json=[kind.job(1), kind.job(2)] if skip == 0 else [kind.job(2)])

    with pytest.raises(PublicSourceConnectorError) as captured:
        _collect(kind.build(httpx.MockTransport(handle), page_size=2), reference_time)

    assert captured.value.code == "unstable_pagination"


def test_lever_documented_fields_drive_location_mode_and_description(
    reference_time: datetime,
) -> None:
    kind = KINDS[1]
    job = {
        **kind.job(1),
        "country": "pt",
        "workplaceType": "hybrid",
        "lists": [{"text": "Requisitos", "content": "<li>Python ficticio</li>"}],
        "additional": "<p>Beneficio ficticio.</p>",
    }
    unspecified = {**kind.job(2), "workplaceType": "unspecified", "country": None}

    batch = _collect(kind.build(_json(kind, [job, unspecified])), reference_time)

    first, second = batch.records
    assert first.content.country_code == "PT"
    assert first.content.work_mode is WorkMode.HYBRID
    assert first.content.contract_type is ContractType.UNKNOWN
    assert "Requisitos\nPython ficticio" in first.content.description
    assert first.content.description.endswith("Beneficio ficticio.")
    assert first.source_published_at is None
    assert second.content.work_mode is WorkMode.UNKNOWN
    # No documented country and no country in the location text: unknown, not BR.
    assert second.content.country_code is None


def test_lever_region_fixes_api_and_posting_hosts(reference_time: datetime) -> None:
    kind = KINDS[1]
    eu_job = {**kind.job(1), "hostedUrl": "https://jobs.eu.lever.co/empresa-ficticia/lever-1"}
    hosts: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        hosts.append(request.url.host)
        return httpx.Response(200, json=[eu_job, kind.job(2)])

    batch = _collect(kind.build(httpx.MockTransport(handle), region="eu"), reference_time)

    assert hosts == ["api.eu.lever.co"]
    assert [record.original_id for record in batch.records] == ["lever-1"]
    assert batch.errors[0].original_id == "lever-2"


def test_ashby_omits_unlisted_postings_from_the_batch_and_total(
    reference_time: datetime,
) -> None:
    kind = KINDS[2]
    jobs = [kind.job(1), {**kind.job(2), "isListed": False}]

    batch = _collect(kind.build(_json(kind, jobs)), reference_time)

    assert [record.original_id for record in batch.records] == [kind.identity(1)]
    assert batch.total_reported == 1
    assert batch.complete_listing


def test_ashby_documented_fields_drive_identity_contract_and_dates(
    reference_time: datetime,
) -> None:
    kind = KINDS[2]
    job = {
        **kind.job(1),
        "employmentType": "Contract",
        "workplaceType": "OnSite",
        "address": {"postalAddress": {"addressCountry": "Brazil"}},
        "publishedAt": "2026-11-30T16:21:55.393+00:00",
    }
    foreign_host = {**kind.job(2), "jobUrl": "https://example.test/EmpresaFicticia/vaga-2"}

    batch = _collect(kind.build(_json(kind, [job, foreign_host])), reference_time)

    (record,) = batch.records
    assert record.content.contract_type is ContractType.CONTRACT
    assert record.content.work_mode is WorkMode.ONSITE
    assert record.content.country_code == "BR"
    assert record.source_published_at is not None
    assert record.source_published_at.isoformat() == "2026-11-30T16:21:55.393000+00:00"
    assert batch.errors[0].code == "invalid_source_record"
    assert batch.errors[0].original_id is None


def test_lever_country_outside_alpha2_is_ignored_not_fatal(reference_time: datetime) -> None:
    kind = KINDS[1]
    jobs = [
        {**kind.job(1), "country": "Brazil", "categories": {"location": "Remote - Brazil"}},
        {**kind.job(2), "country": "Brasil do Sul ficticio", "categories": {}},
    ]

    batch = _collect(kind.build(_json(kind, jobs)), reference_time)

    assert batch.errors == ()
    assert [record.content.country_code for record in batch.records] == ["BR", None]


def test_lever_pagination_stops_at_the_collection_deadline(reference_time: datetime) -> None:
    kind = KINDS[1]
    jobs = [kind.job(n) for n in range(1, 6)]

    async def slow(request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(0.1)
        skip = int(request.url.params["skip"])
        return httpx.Response(200, json=jobs[skip : skip + 1])

    config = LeverSourceConfig.model_validate(
        {
            **_COMMON,
            "connector": "lever",
            "source_id": "lever-ficticia",
            "site": "empresa-ficticia",
            "policy_documentation_url": "https://github.com/lever/postings-api",
            "page_size": 1,
        }
    )
    connector = LeverPostingsConnector(
        config, transport=httpx.MockTransport(slow), collection_deadline_seconds=0.25
    )

    with pytest.raises(PublicSourceConnectorError) as captured:
        _collect(connector, reference_time)

    assert captured.value.code == "collection_deadline_exceeded"
    assert captured.value.retryable


def test_lever_collection_deadline_always_ends_before_the_lease() -> None:
    base = {
        **_COMMON,
        "connector": "lever",
        "source_id": "lever-ficticia",
        "site": "empresa-ficticia",
        "policy_documentation_url": "https://github.com/lever/postings-api",
    }
    config = LeverSourceConfig.model_validate(base)

    assert config.timeout_seconds < config.collection_deadline_seconds
    assert config.collection_deadline_seconds < config.monitoring.lease_seconds
    with pytest.raises(ValueError, match="twice the request timeout"):
        LeverSourceConfig.model_validate(
            {**base, "timeout_seconds": 20.0, "monitoring": {"lease_seconds": 30}}
        )

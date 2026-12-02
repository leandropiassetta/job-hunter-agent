"""Bounded read-only HTTP shared by the public source connectors."""

from __future__ import annotations

import httpx

from job_hunter.application.public_sources import PublicSourceConnectorError

USER_AGENT = "JobHunterAgent/0.1 read-only-public-jobs"


async def fetch_bounded_json(
    endpoint: str,
    *,
    expected_host: str,
    timeout_seconds: float,
    max_response_bytes: int,
    transport: httpx.AsyncBaseTransport | None,
    error_type: type[PublicSourceConnectorError],
    label: str,
    source_id: str,
) -> bytes:
    """GET one fixed endpoint and return its JSON bytes, or fail without side effects.

    No credentials, environment proxies or redirects; the host, status, content
    type and size are checked before any byte is returned.
    """

    try:
        async with (
            httpx.AsyncClient(
                follow_redirects=False,
                timeout=httpx.Timeout(timeout_seconds),
                transport=transport,
                trust_env=False,
            ) as client,
            client.stream(
                "GET",
                endpoint,
                headers={"Accept": "application/json", "User-Agent": USER_AGENT},
            ) as response,
        ):
            return await _read_response(
                response,
                expected_host=expected_host,
                max_response_bytes=max_response_bytes,
                error_type=error_type,
                label=label,
            )
    except PublicSourceConnectorError:
        raise
    except httpx.HTTPError as error:
        raise error_type(
            f"{label} request failed for source {source_id}",
            code="network_error",
            retryable=True,
        ) from error


async def _read_response(
    response: httpx.Response,
    *,
    expected_host: str,
    max_response_bytes: int,
    error_type: type[PublicSourceConnectorError],
    label: str,
) -> bytes:
    if response.request.url.host != expected_host:
        raise error_type(f"{label} response came from an unexpected host", code="unexpected_host")
    if response.is_redirect:
        raise error_type(f"{label} redirects are not followed", code="redirect_rejected")
    if response.status_code != 200:
        raise error_type(
            f"{label} returned unexpected HTTP status {response.status_code}",
            code="http_status",
            retryable=response.status_code == 429 or response.status_code >= 500,
        )

    content_type = response.headers.get("content-type", "")
    if content_type.split(";", 1)[0].strip().casefold() != "application/json":
        raise error_type(f"{label} response is not JSON", code="unexpected_content_type")

    content_length = response.headers.get("content-length")
    if content_length is not None:
        try:
            declared_size = int(content_length)
        except ValueError as error:
            raise error_type(
                f"{label} returned an invalid Content-Length",
                code="invalid_content_length",
            ) from error
        if declared_size < 0:
            raise error_type(
                f"{label} returned an invalid Content-Length",
                code="invalid_content_length",
            )
        if declared_size > max_response_bytes:
            raise error_type(f"{label} response exceeds the size limit", code="response_too_large")

    chunks: list[bytes] = []
    received = 0
    async for chunk in response.aiter_bytes():
        received += len(chunk)
        if received > max_response_bytes:
            raise error_type(f"{label} response exceeds the size limit", code="response_too_large")
        chunks.append(chunk)
    return b"".join(chunks)

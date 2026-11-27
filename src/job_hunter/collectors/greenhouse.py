"""Read-only adapter for the public Greenhouse Job Board API."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from typing import Any

import httpx
from bs4 import BeautifulSoup
from pydantic import AnyHttpUrl, AwareDatetime, BaseModel, ConfigDict, Field, ValidationError

from job_hunter.application.public_sources import (
    PublicCollectionBatch,
    PublicCollectionError,
    PublicJobRecord,
    PublicSourceConnectorError,
)
from job_hunter.collectors.location_text import parse_location_text
from job_hunter.config.greenhouse_models import GreenhouseSourceConfig
from job_hunter.domain.catalog import SourcePostingContent
from job_hunter.domain.enums import (
    ContractType,
    JobAvailability,
    Seniority,
    SourceAccessMethod,
    WorkMode,
)

GREENHOUSE_API_HOST = "boards-api.greenhouse.io"
GREENHOUSE_ADAPTER_VERSION = "greenhouse-job-board-3"
GREENHOUSE_SCHEMA_VERSION = "2"


class GreenhouseConnectorError(PublicSourceConnectorError):
    """Raised when no trustworthy Greenhouse collection batch can be produced."""


class _GreenhouseLocation(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=500)


class _GreenhouseJob(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    id: int = Field(ge=0)
    title: str = Field(min_length=1, max_length=500)
    absolute_url: AnyHttpUrl
    location: _GreenhouseLocation
    content: str = Field(min_length=1)
    language: str | None = Field(default=None, min_length=1, max_length=50)


def _canonical_sha256(value: Any) -> str:
    encoded = json.dumps(
        value,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


def _fold(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    return "".join(
        character for character in decomposed if not unicodedata.combining(character)
    ).casefold()


def _description_text(content: str) -> str:
    soup = BeautifulSoup(content, "html.parser")
    for inactive_content in soup(("script", "style")):
        inactive_content.decompose()
    text = soup.get_text(separator="\n", strip=True)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines)


def _work_mode(title: str, location: str) -> WorkMode:
    evidence = _fold(f"{title} {location}")
    if re.search(r"\b(hybrid|hibrido|hibrida)\b", evidence):
        return WorkMode.HYBRID
    if re.search(r"\b(remote|remoto|remota|home office)\b", evidence):
        return WorkMode.REMOTE
    return WorkMode.UNKNOWN


def _seniority(title: str) -> Seniority:
    folded = _fold(title)
    if re.search(r"\b(tech lead|technical lead|engineering lead)\b", folded):
        return Seniority.TECH_LEAD
    if re.search(r"\b(staff|principal|specialist|especialista)\b", folded):
        return Seniority.SPECIALIST
    if re.search(r"\b(senior|sr)\b", folded):
        return Seniority.SENIOR
    if re.search(r"\b(mid|pleno)\b", folded):
        return Seniority.MID
    if re.search(r"\b(junior|jr)\b", folded):
        return Seniority.JUNIOR
    return Seniority.UNKNOWN


class GreenhouseJobBoardConnector:
    """Fetch and normalize one explicitly approved Greenhouse board."""

    def __init__(
        self,
        config: GreenhouseSourceConfig,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._config = config
        self._transport = transport

    async def collect(self, *, retrieved_at: AwareDatetime) -> PublicCollectionBatch:
        if not self._config.enabled or not self._config.access_approved:
            raise GreenhouseConnectorError(
                "Greenhouse source is not enabled and approved",
                code="source_not_approved",
            )

        endpoint = (
            f"https://{GREENHOUSE_API_HOST}/v1/boards/{self._config.board_token}/jobs?content=true"
        )
        timeout = httpx.Timeout(self._config.timeout_seconds)
        try:
            async with (
                httpx.AsyncClient(
                    follow_redirects=False,
                    timeout=timeout,
                    transport=self._transport,
                    trust_env=False,
                ) as client,
                client.stream(
                    "GET",
                    endpoint,
                    headers={
                        "Accept": "application/json",
                        "User-Agent": "JobHunterAgent/0.1 read-only-public-jobs",
                    },
                ) as response,
            ):
                raw_response = await self._read_response(response)
        except GreenhouseConnectorError:
            raise
        except httpx.HTTPError as error:
            raise GreenhouseConnectorError(
                f"Greenhouse request failed for source {self._config.source_id}",
                code="network_error",
                retryable=True,
            ) from error

        return self._parse_batch(
            raw_response,
            retrieved_at=retrieved_at,
            source_reference=endpoint,
        )

    async def _read_response(self, response: httpx.Response) -> bytes:
        if response.request.url.host != GREENHOUSE_API_HOST:
            raise GreenhouseConnectorError(
                "Greenhouse response came from an unexpected host",
                code="unexpected_host",
            )
        if response.is_redirect:
            raise GreenhouseConnectorError(
                "Greenhouse redirects are not followed",
                code="redirect_rejected",
            )
        if response.status_code != 200:
            raise GreenhouseConnectorError(
                f"Greenhouse returned unexpected HTTP status {response.status_code}",
                code="http_status",
                retryable=response.status_code == 429 or response.status_code >= 500,
            )

        content_type = response.headers.get("content-type", "")
        if content_type.split(";", 1)[0].strip().casefold() != "application/json":
            raise GreenhouseConnectorError(
                "Greenhouse response is not JSON",
                code="unexpected_content_type",
            )

        content_length = response.headers.get("content-length")
        if content_length is not None:
            try:
                declared_size = int(content_length)
            except ValueError as error:
                raise GreenhouseConnectorError(
                    "Greenhouse returned an invalid Content-Length",
                    code="invalid_content_length",
                ) from error
            if declared_size < 0:
                raise GreenhouseConnectorError(
                    "Greenhouse returned an invalid Content-Length",
                    code="invalid_content_length",
                )
            if declared_size > self._config.max_response_bytes:
                raise GreenhouseConnectorError(
                    "Greenhouse response exceeds the size limit",
                    code="response_too_large",
                )

        chunks: list[bytes] = []
        received = 0
        async for chunk in response.aiter_bytes():
            received += len(chunk)
            if received > self._config.max_response_bytes:
                raise GreenhouseConnectorError(
                    "Greenhouse response exceeds the size limit",
                    code="response_too_large",
                )
            chunks.append(chunk)
        return b"".join(chunks)

    def _parse_batch(
        self,
        raw_response: bytes,
        *,
        retrieved_at: AwareDatetime,
        source_reference: str,
    ) -> PublicCollectionBatch:
        try:
            document = json.loads(raw_response)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise GreenhouseConnectorError(
                "Greenhouse returned invalid JSON",
                code="invalid_json",
            ) from error
        if not isinstance(document, dict) or not isinstance(document.get("jobs"), list):
            raise GreenhouseConnectorError(
                "Greenhouse response has an invalid jobs envelope",
                code="invalid_envelope",
            )

        raw_jobs: list[Any] = document["jobs"]
        if len(raw_jobs) > self._config.max_jobs:
            raise GreenhouseConnectorError(
                "Greenhouse response exceeds the configured job limit",
                code="job_limit_exceeded",
            )

        records: list[PublicJobRecord] = []
        errors: list[PublicCollectionError] = []
        seen_ids: set[str] = set()
        for raw_job in raw_jobs:
            original_id = _raw_original_id(raw_job)
            try:
                job = _GreenhouseJob.model_validate(raw_job)
                original_id = str(job.id)
                if original_id in seen_ids:
                    raise ValueError("duplicate original job id in source response")
                seen_ids.add(original_id)
                description = _description_text(job.content)
                if not description:
                    raise ValueError("job description is empty after HTML normalization")
                location = job.location.name
                parsed_location = parse_location_text(location)
                artifact_sha256 = _canonical_sha256(raw_job)
                content = SourcePostingContent(
                    availability=JobAvailability.OPEN,
                    title=job.title,
                    company=self._config.company_name,
                    country_code=parsed_location.country_code,
                    state_code=parsed_location.state_code,
                    city=parsed_location.city,
                    region=location,
                    work_mode=_work_mode(job.title, location),
                    contract_type=ContractType.UNKNOWN,
                    seniority=_seniority(job.title),
                    job_language=job.language,
                    description=description,
                )
                records.append(
                    PublicJobRecord(
                        original_id=original_id,
                        original_url=job.absolute_url,
                        artifact_sha256=artifact_sha256,
                        payload_sha256=_canonical_sha256(
                            {
                                "artifact_sha256": artifact_sha256,
                                "content": content.model_dump(mode="json"),
                                "original_url": str(job.absolute_url),
                                "source_published_at": None,
                            }
                        ),
                        content=content,
                    )
                )
            except (ValidationError, ValueError, TypeError) as error:
                errors.append(
                    PublicCollectionError(
                        original_id=original_id,
                        code="invalid_source_record",
                        message=_bounded_error_message(error),
                    )
                )

        return PublicCollectionBatch(
            source_id=self._config.source_id,
            retrieved_at=retrieved_at,
            source_reference=source_reference,
            ingestion_method=SourceAccessMethod.OFFICIAL_API,
            adapter_version=GREENHOUSE_ADAPTER_VERSION,
            schema_version=GREENHOUSE_SCHEMA_VERSION,
            response_sha256=hashlib.sha256(raw_response).hexdigest(),
            total_reported=len(raw_jobs),
            records=tuple(records),
            errors=tuple(errors),
        )


def _raw_original_id(raw_job: Any) -> str | None:
    if not isinstance(raw_job, dict):
        return None
    raw_id = raw_job.get("id")
    return str(raw_id)[:200] if raw_id is not None else None


def _bounded_error_message(error: Exception) -> str:
    if isinstance(error, ValidationError):
        details = error.errors(include_input=False, include_url=False)
        fields = ", ".join(
            ".".join(str(part) for part in detail["loc"]) or "record" for detail in details[:5]
        )
        return f"source record failed validation at: {fields}"[:500]
    message = " ".join(str(error).split())
    return message[:500] or "source record validation failed"

"""Read-only adapter for the public Greenhouse Job Board API."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

import httpx
from pydantic import AnyHttpUrl, AwareDatetime, BaseModel, ConfigDict, Field, ValidationError

from job_hunter.application.public_sources import (
    PublicCollectionBatch,
    PublicCollectionError,
    PublicJobRecord,
    PublicSourceConnectorError,
)
from job_hunter.collectors.location_text import parse_location_text
from job_hunter.collectors.normalization import (
    bounded_error_message,
    canonical_sha256,
    description_text,
    fold,
    raw_original_id,
    seniority_from_title,
)
from job_hunter.collectors.public_http import fetch_bounded_json
from job_hunter.config.greenhouse_models import GreenhouseSourceConfig
from job_hunter.domain.catalog import SourcePostingContent
from job_hunter.domain.enums import (
    ContractType,
    JobAvailability,
    SourceAccessMethod,
    WorkMode,
)

GREENHOUSE_API_HOST = "boards-api.greenhouse.io"
GREENHOUSE_ADAPTER_VERSION = "greenhouse-job-board-4"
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


def _work_mode(title: str, location: str) -> WorkMode:
    evidence = fold(f"{title} {location}")
    if re.search(r"\b(hybrid|hibrido|hibrida)\b", evidence):
        return WorkMode.HYBRID
    if re.search(r"\b(remote|remoto|remota|home office)\b", evidence):
        return WorkMode.REMOTE
    return WorkMode.UNKNOWN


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
        raw_response = await fetch_bounded_json(
            endpoint,
            expected_host=GREENHOUSE_API_HOST,
            timeout_seconds=self._config.timeout_seconds,
            max_response_bytes=self._config.max_response_bytes,
            transport=self._transport,
            error_type=GreenhouseConnectorError,
            label="Greenhouse",
            source_id=self._config.source_id,
        )
        return self._parse_batch(
            raw_response,
            retrieved_at=retrieved_at,
            source_reference=endpoint,
        )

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
            original_id = raw_original_id(raw_job)
            try:
                job = _GreenhouseJob.model_validate(raw_job)
                original_id = str(job.id)
                if original_id in seen_ids:
                    raise ValueError("duplicate original job id in source response")
                seen_ids.add(original_id)
                description = description_text(job.content)
                if not description:
                    raise ValueError("job description is empty after HTML normalization")
                location = job.location.name
                parsed_location = parse_location_text(location)
                artifact_sha256 = canonical_sha256(raw_job)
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
                    seniority=seniority_from_title(job.title),
                    job_language=job.language,
                    description=description,
                )
                records.append(
                    PublicJobRecord(
                        original_id=original_id,
                        original_url=job.absolute_url,
                        artifact_sha256=artifact_sha256,
                        payload_sha256=canonical_sha256(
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
                        message=bounded_error_message(error),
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
            complete_listing=True,
            records=tuple(records),
            errors=tuple(errors),
        )

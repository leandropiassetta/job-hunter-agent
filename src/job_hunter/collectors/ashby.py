"""Read-only adapter for the public Ashby Job Posting API (ADR-0028)."""

from __future__ import annotations

import hashlib
import json
from typing import Any

import httpx
from pydantic import AnyHttpUrl, AwareDatetime, BaseModel, ConfigDict, Field, ValidationError

from job_hunter.application.public_sources import (
    PublicCollectionBatch,
    PublicCollectionError,
    PublicJobRecord,
    PublicSourceConnectorError,
)
from job_hunter.collectors.location_text import COUNTRY_CODES, parse_location_text
from job_hunter.collectors.normalization import (
    bounded_error_message,
    canonical_sha256,
    description_text,
    fold,
    seniority_from_title,
)
from job_hunter.collectors.public_http import fetch_bounded_json
from job_hunter.config.public_source_models import AshbySourceConfig
from job_hunter.domain.catalog import SourcePostingContent
from job_hunter.domain.enums import (
    ContractType,
    JobAvailability,
    SourceAccessMethod,
    WorkMode,
)

ASHBY_ADAPTER_VERSION = "ashby-job-board-1"
ASHBY_SCHEMA_VERSION = "1"
ASHBY_API_HOST = "api.ashbyhq.com"
ASHBY_JOBS_HOST = "jobs.ashbyhq.com"
_WORK_MODES = {
    "Remote": WorkMode.REMOTE,
    "Hybrid": WorkMode.HYBRID,
    "OnSite": WorkMode.ONSITE,
}
# Only documented values with a direct equivalent; nothing maps to CLT or PJ.
_CONTRACT_TYPES = {
    "FullTime": ContractType.FULL_TIME,
    "PartTime": ContractType.PART_TIME,
    "Intern": ContractType.INTERNSHIP,
    "Contract": ContractType.CONTRACT,
    "Temporary": ContractType.TEMPORARY,
}


class AshbyConnectorError(PublicSourceConnectorError):
    """Raised when no trustworthy Ashby collection batch can be produced."""


class _AshbyPostalAddress(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    addressCountry: str | None = Field(default=None, max_length=100)  # noqa: N815


class _AshbyAddress(BaseModel):
    model_config = ConfigDict(extra="ignore")

    postalAddress: _AshbyPostalAddress | None = None  # noqa: N815


class _AshbyJob(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=500)
    jobUrl: AnyHttpUrl  # noqa: N815 - documented field name
    location: str | None = Field(default=None, max_length=500)
    address: _AshbyAddress | None = None
    workplaceType: str | None = Field(default=None, max_length=50)  # noqa: N815
    employmentType: str | None = Field(default=None, max_length=50)  # noqa: N815
    descriptionHtml: str = Field(min_length=1)  # noqa: N815
    publishedAt: AwareDatetime | None = None  # noqa: N815


class AshbyJobBoardConnector:
    """Fetch one explicitly approved Ashby job board.

    The official contract returns every currently published posting in one
    response, so the batch declares ``complete_listing``; postings with
    ``isListed`` false are available only by direct link and are left out of
    the batch and of its total (ADR-0028, decision 2).
    """

    def __init__(
        self,
        config: AshbySourceConfig,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._config = config
        self._transport = transport

    async def collect(self, *, retrieved_at: AwareDatetime) -> PublicCollectionBatch:
        if not self._config.enabled or not self._config.access_approved:
            raise AshbyConnectorError(
                "Ashby source is not enabled and approved",
                code="source_not_approved",
            )
        endpoint = f"https://{ASHBY_API_HOST}/posting-api/job-board/{self._config.job_board_name}"
        raw_response = await fetch_bounded_json(
            endpoint,
            expected_host=ASHBY_API_HOST,
            timeout_seconds=self._config.timeout_seconds,
            max_response_bytes=self._config.max_response_bytes,
            transport=self._transport,
            error_type=AshbyConnectorError,
            label="Ashby",
            source_id=self._config.source_id,
        )
        return self._parse_batch(raw_response, retrieved_at=retrieved_at, source_reference=endpoint)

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
            raise AshbyConnectorError("Ashby returned invalid JSON", code="invalid_json") from error
        if not isinstance(document, dict) or not isinstance(document.get("jobs"), list):
            raise AshbyConnectorError(
                "Ashby response has an invalid jobs envelope",
                code="invalid_envelope",
            )
        listed = [job for job in document["jobs"] if not _unlisted(job)]
        if len(listed) > self._config.max_jobs:
            raise AshbyConnectorError(
                "Ashby response exceeds the configured job limit",
                code="job_limit_exceeded",
            )
        records: list[PublicJobRecord] = []
        errors: list[PublicCollectionError] = []
        seen: set[str] = set()
        for raw_job in listed:
            original_id = _raw_identity(raw_job)
            try:
                record = self._record(raw_job)
                if record.original_id in seen:
                    raise ValueError("duplicate original job id in source response")
                seen.add(record.original_id)
                records.append(record)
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
            adapter_version=ASHBY_ADAPTER_VERSION,
            schema_version=ASHBY_SCHEMA_VERSION,
            response_sha256=hashlib.sha256(raw_response).hexdigest(),
            total_reported=len(listed),
            complete_listing=True,
            records=tuple(records),
            errors=tuple(errors),
        )

    def _record(self, raw_job: Any) -> PublicJobRecord:
        job = _AshbyJob.model_validate(raw_job)
        identity = _identity(job.jobUrl)
        description = description_text(job.descriptionHtml)
        if not description:
            raise ValueError("job description is empty after HTML normalization")
        parsed = parse_location_text(job.location or "")
        postal = job.address.postalAddress if job.address is not None else None
        country_text = postal.addressCountry if postal is not None else None
        country = COUNTRY_CODES.get(fold(country_text).strip()) if country_text else None
        content = SourcePostingContent(
            availability=JobAvailability.OPEN,
            title=job.title,
            company=self._config.company_name,
            country_code=country or parsed.country_code,
            state_code=parsed.state_code,
            city=parsed.city,
            region=job.location,
            work_mode=_WORK_MODES.get(job.workplaceType or "", WorkMode.UNKNOWN),
            contract_type=_CONTRACT_TYPES.get(job.employmentType or "", ContractType.UNKNOWN),
            seniority=seniority_from_title(job.title),
            job_language=None,
            description=description,
        )
        artifact_sha256 = canonical_sha256(raw_job)
        return PublicJobRecord(
            original_id=identity,
            original_url=job.jobUrl,
            source_published_at=job.publishedAt,
            artifact_sha256=artifact_sha256,
            payload_sha256=canonical_sha256(
                {
                    "artifact_sha256": artifact_sha256,
                    "content": content.model_dump(mode="json"),
                    "original_url": str(job.jobUrl),
                    "source_published_at": (
                        job.publishedAt.isoformat() if job.publishedAt is not None else None
                    ),
                }
            ),
            content=content,
        )


def _unlisted(raw_job: Any) -> bool:
    return isinstance(raw_job, dict) and raw_job.get("isListed") is False


def _identity(job_url: AnyHttpUrl) -> str:
    """The documented ``jobUrl`` path identifies the posting (no id is documented)."""

    if job_url.host != ASHBY_JOBS_HOST:
        raise ValueError("job URL is not on the Ashby hosted jobs page")
    path = (job_url.path or "").strip("/")
    if not path or len(path) > 200:
        raise ValueError("job URL has no usable path identity")
    return path


def _raw_identity(raw_job: Any) -> str | None:
    if not isinstance(raw_job, dict) or not isinstance(raw_job.get("jobUrl"), str):
        return None
    try:
        return _identity(AnyHttpUrl(raw_job["jobUrl"]))
    except (ValidationError, ValueError):
        return None

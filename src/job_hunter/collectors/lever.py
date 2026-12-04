"""Read-only adapter for the public Lever Postings API (ADR-0028)."""

from __future__ import annotations

import asyncio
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
    raw_original_id,
    seniority_from_title,
)
from job_hunter.collectors.public_http import fetch_bounded_json
from job_hunter.config.public_source_models import LeverSourceConfig
from job_hunter.domain.catalog import SourcePostingContent
from job_hunter.domain.enums import (
    ContractType,
    JobAvailability,
    SourceAccessMethod,
    WorkMode,
)

LEVER_ADAPTER_VERSION = "lever-postings-1"
LEVER_SCHEMA_VERSION = "1"
LEVER_API_HOSTS = {"global": "api.lever.co", "eu": "api.eu.lever.co"}
LEVER_POSTING_HOSTS = {"global": "jobs.lever.co", "eu": "jobs.eu.lever.co"}
_ALPHA2 = re.compile(r"[A-Z]{2}")
_WORK_MODES = {
    "remote": WorkMode.REMOTE,
    "hybrid": WorkMode.HYBRID,
    "on-site": WorkMode.ONSITE,
}


class LeverConnectorError(PublicSourceConnectorError):
    """Raised when no trustworthy Lever collection batch can be produced."""


class _LeverCategories(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    location: str | None = Field(default=None, max_length=500)


class _LeverList(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    text: str = Field(default="", max_length=500)
    content: str = ""


class _LeverPosting(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    id: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=500)
    hostedUrl: AnyHttpUrl  # noqa: N815 - documented field name
    categories: _LeverCategories = Field(default_factory=_LeverCategories)
    # Documented as alpha-2 or null; other values are ignored, never fatal.
    country: str | None = Field(default=None, max_length=100)
    workplaceType: str | None = Field(default=None, max_length=50)  # noqa: N815
    description: str = ""
    lists: list[_LeverList] = Field(default_factory=list, max_length=100)
    additional: str = ""


class LeverPostingsConnector:
    """Page through one explicitly approved Lever site.

    The official contract documents paginated listings without proof of
    exhaustion, so the batch never declares ``complete_listing`` and no absence
    is inferred from it (ADR-0028, decision 2).
    """

    def __init__(
        self,
        config: LeverSourceConfig,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        collection_deadline_seconds: float | None = None,
    ) -> None:
        self._config = config
        self._transport = transport
        self._deadline_seconds = (
            config.collection_deadline_seconds
            if collection_deadline_seconds is None
            else collection_deadline_seconds
        )

    @property
    def _api_host(self) -> str:
        return LEVER_API_HOSTS[self._config.region]

    async def collect(self, *, retrieved_at: AwareDatetime) -> PublicCollectionBatch:
        if not self._config.enabled or not self._config.access_approved:
            raise LeverConnectorError(
                "Lever source is not enabled and approved",
                code="source_not_approved",
            )
        # Every page must finish well inside the job lease, which is not
        # renewed during collection; otherwise another worker could recover the
        # job while this one still pages (ADR-0028, F20F-008).
        try:
            async with asyncio.timeout(self._deadline_seconds):
                return await self._collect_pages(retrieved_at)
        except TimeoutError as error:
            raise LeverConnectorError(
                "Lever pagination exceeded the collection deadline",
                code="collection_deadline_exceeded",
                retryable=True,
            ) from error

    async def _collect_pages(self, retrieved_at: AwareDatetime) -> PublicCollectionBatch:
        base = f"https://{self._api_host}/v0/postings/{self._config.site}?mode=json"
        page_size = self._config.page_size
        raw_postings: list[Any] = []
        page_hashes: list[str] = []
        seen: set[str] = set()
        while True:
            raw_page = await fetch_bounded_json(
                f"{base}&skip={len(raw_postings)}&limit={page_size}",
                expected_host=self._api_host,
                timeout_seconds=self._config.timeout_seconds,
                max_response_bytes=self._config.max_response_bytes,
                transport=self._transport,
                error_type=LeverConnectorError,
                label="Lever",
                source_id=self._config.source_id,
            )
            page_hashes.append(hashlib.sha256(raw_page).hexdigest())
            page = _parse_page(raw_page)
            for raw_posting in page:
                identity = raw_original_id(raw_posting)
                if identity is not None and identity in seen:
                    raise LeverConnectorError(
                        "Lever pages overlap; the listing changed while paging",
                        code="unstable_pagination",
                        retryable=True,
                    )
                if identity is not None:
                    seen.add(identity)
            raw_postings.extend(page)
            if len(raw_postings) > self._config.max_jobs:
                raise LeverConnectorError(
                    "Lever response exceeds the configured job limit",
                    code="job_limit_exceeded",
                )
            if len(page) < page_size:
                break
        return self._batch(
            raw_postings,
            retrieved_at=retrieved_at,
            source_reference=base,
            response_sha256=canonical_sha256(page_hashes),
        )

    def _batch(
        self,
        raw_postings: list[Any],
        *,
        retrieved_at: AwareDatetime,
        source_reference: str,
        response_sha256: str,
    ) -> PublicCollectionBatch:
        records: list[PublicJobRecord] = []
        errors: list[PublicCollectionError] = []
        for raw_posting in raw_postings:
            original_id = raw_original_id(raw_posting)
            try:
                records.append(self._record(raw_posting))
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
            adapter_version=LEVER_ADAPTER_VERSION,
            schema_version=LEVER_SCHEMA_VERSION,
            response_sha256=response_sha256,
            total_reported=len(raw_postings),
            complete_listing=False,
            records=tuple(records),
            errors=tuple(errors),
        )

    def _record(self, raw_posting: Any) -> PublicJobRecord:
        posting = _LeverPosting.model_validate(raw_posting)
        if posting.hostedUrl.host != LEVER_POSTING_HOSTS[self._config.region]:
            raise ValueError("posting URL is not on the Lever hosted jobs page")
        sections = [description_text(posting.description)]
        for item in posting.lists:
            sections.extend([item.text, description_text(item.content)])
        sections.append(description_text(posting.additional))
        description = "\n".join(section for section in sections if section)
        if not description:
            raise ValueError("job description is empty after HTML normalization")
        location = posting.categories.location
        parsed = parse_location_text(location or "")
        # Documented as ISO 3166-1 alpha-2 or null; anything else stays unknown.
        country = (posting.country or "").strip().upper() or None
        if country is not None and not _ALPHA2.fullmatch(country):
            country = None
        content = SourcePostingContent(
            availability=JobAvailability.OPEN,
            title=posting.text,
            company=self._config.company_name,
            country_code=country or parsed.country_code,
            state_code=parsed.state_code,
            city=parsed.city,
            region=location,
            work_mode=_WORK_MODES.get((posting.workplaceType or "").casefold(), WorkMode.UNKNOWN),
            contract_type=ContractType.UNKNOWN,
            seniority=seniority_from_title(posting.text),
            job_language=None,
            description=description,
        )
        artifact_sha256 = canonical_sha256(raw_posting)
        return PublicJobRecord(
            original_id=posting.id,
            original_url=posting.hostedUrl,
            artifact_sha256=artifact_sha256,
            payload_sha256=canonical_sha256(
                {
                    "artifact_sha256": artifact_sha256,
                    "content": content.model_dump(mode="json"),
                    "original_url": str(posting.hostedUrl),
                    "source_published_at": None,
                }
            ),
            content=content,
        )


def _parse_page(raw_page: bytes) -> list[Any]:
    try:
        document = json.loads(raw_page)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise LeverConnectorError("Lever returned invalid JSON", code="invalid_json") from error
    if not isinstance(document, list):
        raise LeverConnectorError(
            "Lever response has an invalid postings envelope",
            code="invalid_envelope",
        )
    return document

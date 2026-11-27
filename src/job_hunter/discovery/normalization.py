"""Conservative identity normalization for discovered public sources."""

from __future__ import annotations

from hashlib import sha256
from urllib.parse import urlsplit, urlunsplit

from pydantic import AnyHttpUrl

from job_hunter.domain.discovery import DiscoveryEvidence


def canonical_domain(value: str | AnyHttpUrl) -> str:
    host = urlsplit(str(value)).hostname
    if host is None:
        raise ValueError("source URL must contain a hostname")
    normalized = host.casefold().rstrip(".").removeprefix("www.")
    if not normalized:
        raise ValueError("source URL must contain a non-empty hostname")
    return normalized.encode("idna").decode("ascii")


def normalized_url_identity(value: str | AnyHttpUrl) -> str:
    parts = urlsplit(str(value))
    host = canonical_domain(value)
    port = parts.port
    netloc = host if port is None else f"{host}:{port}"
    path = parts.path or "/"
    return urlunsplit((parts.scheme.casefold(), netloc, path, parts.query, ""))


def candidate_key(domain: str) -> str:
    return f"domain:{domain}"


def evidence_fingerprint(evidence: DiscoveryEvidence) -> str:
    content_identity = evidence.content_fingerprint or normalized_url_identity(
        evidence.evidence_url
    )
    value = "|".join(
        (
            evidence.strategy_id,
            evidence.evidence_type.value,
            canonical_domain(evidence.homepage_url),
            content_identity,
        )
    )
    return sha256(value.encode("utf-8")).hexdigest()

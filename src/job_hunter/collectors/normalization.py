"""Normalization helpers shared by the public source connectors."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from typing import Any

from bs4 import BeautifulSoup
from pydantic import ValidationError

from job_hunter.domain.enums import Seniority


def canonical_sha256(value: Any) -> str:
    encoded = json.dumps(
        value,
        ensure_ascii=True,
        separators=(",", ":"),
        sort_keys=True,
    ).encode()
    return hashlib.sha256(encoded).hexdigest()


def fold(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    return "".join(
        character for character in decomposed if not unicodedata.combining(character)
    ).casefold()


def description_text(content: str) -> str:
    """Visible text of untrusted HTML, without scripts or styles."""

    soup = BeautifulSoup(content, "html.parser")
    for inactive_content in soup(("script", "style")):
        inactive_content.decompose()
    text = soup.get_text(separator="\n", strip=True)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines)


def seniority_from_title(title: str) -> Seniority:
    folded = fold(title)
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


def raw_original_id(raw_job: Any, key: str = "id") -> str | None:
    if not isinstance(raw_job, dict):
        return None
    raw_id = raw_job.get(key)
    return str(raw_id)[:200] if raw_id is not None else None


def bounded_error_message(error: Exception) -> str:
    if isinstance(error, ValidationError):
        details = error.errors(include_input=False, include_url=False)
        fields = ", ".join(
            ".".join(str(part) for part in detail["loc"]) or "record" for detail in details[:5]
        )
        return f"source record failed validation at: {fields}"[:500]
    message = " ".join(str(error).split())
    return message[:500] or "source record validation failed"

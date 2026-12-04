"""Small deterministic normalization helpers shared by rules."""

import re
import unicodedata
from collections.abc import Mapping, Sequence


def normalize_text(value: str, *, preserve_case: bool = False) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    ascii_value = "".join(
        character for character in decomposed if not unicodedata.combining(character)
    )
    return " ".join((ascii_value if preserve_case else ascii_value.casefold()).split())


def contains_term(text: str, term: str) -> bool:
    normalized_text = normalize_text(text)
    normalized_term = normalize_text(term)
    if not normalized_term:
        return False
    pattern = rf"(?<!\w){re.escape(normalized_term)}(?!\w)"
    return re.search(pattern, normalized_text) is not None


def contains_exact_term(text: str, term: str, *, excluded_phrases: Sequence[str] = ()) -> bool:
    """Match ``term`` case-sensitively on word boundaries after removing excluded phrases."""
    if not term:
        return False
    cleaned = text
    for phrase in excluded_phrases:
        if phrase:
            cleaned = re.sub(re.escape(phrase), " ", cleaned, flags=re.IGNORECASE)
    return re.search(rf"(?<!\w){re.escape(term)}(?!\w)", cleaned) is not None


def canonical_technology(
    value: str,
    aliases: Mapping[str, Sequence[str]],
    case_sensitive_aliases: Mapping[str, Sequence[str]] | None = None,
) -> str:
    normalized_value = normalize_text(value)
    for canonical, candidates in aliases.items():
        if any(contains_term(normalized_value, candidate) for candidate in candidates):
            return canonical
    for canonical, candidates in (case_sensitive_aliases or {}).items():
        if any(normalize_text(candidate) == normalized_value for candidate in candidates):
            return canonical
    return normalized_value

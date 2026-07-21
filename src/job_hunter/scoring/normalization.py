"""Small deterministic normalization helpers shared by rules."""

import re
import unicodedata


def normalize_text(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    ascii_value = "".join(
        character for character in decomposed if not unicodedata.combining(character)
    )
    lowered = ascii_value.casefold()
    return " ".join(lowered.split())


def contains_term(text: str, term: str) -> bool:
    normalized_text = normalize_text(text)
    normalized_term = normalize_text(term)
    if not normalized_term:
        return False
    pattern = rf"(?<!\w){re.escape(normalized_term)}(?!\w)"
    return re.search(pattern, normalized_text) is not None


def canonical_technology(value: str, aliases: dict[str, list[str]]) -> str:
    normalized_value = normalize_text(value)
    for canonical, candidates in aliases.items():
        if any(contains_term(normalized_value, candidate) for candidate in candidates):
            return canonical
    return normalized_value

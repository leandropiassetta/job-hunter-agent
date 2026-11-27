"""Configurable role and fundamental signal matching."""

import re
from collections.abc import Sequence

from job_hunter.config.models import SignalRule
from job_hunter.scoring.normalization import contains_exact_term, contains_term, normalize_text


def signal_matches(
    signal: SignalRule,
    *,
    title: str,
    text: str,
    case_sensitive_exclusions: Sequence[str] = (),
) -> bool:
    evaluated = title if signal.title_only else text
    if any(contains_term(evaluated, term) for term in signal.excluded_terms):
        return False
    if any(contains_term(evaluated, term) for term in signal.terms):
        return True
    return any(
        contains_exact_term(evaluated, term, excluded_phrases=case_sensitive_exclusions)
        for term in signal.case_sensitive_terms
    )


_ROLE_STOPWORDS = frozenset(
    [
        "a",
        "o",
        "as",
        "os",
        "de",
        "da",
        "do",
        "das",
        "dos",
        "e",
        "em",
        "para",
        "of",
        "the",
        "and",
        "for",
        "to",
        "pessoa",
    ]
)
_MASCULINE_ROLE_FORMS = {
    "desenvolvedora": "desenvolvedor",
    "engenheira": "engenheiro",
    "programadora": "programador",
    "arquiteta": "arquiteto",
}


def _role_tokens(value: str) -> set[str]:
    return {
        _MASCULINE_ROLE_FORMS.get(token, token)
        for token in re.findall(r"\w+", normalize_text(value))
        if token not in _ROLE_STOPWORDS
    }


def role_target_matches(title: str, role: str) -> bool:
    """Match when every meaningful token of the role target appears in the title."""
    target = _role_tokens(role)
    return bool(target) and target <= _role_tokens(title)

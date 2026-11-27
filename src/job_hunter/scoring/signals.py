"""Configurable role and fundamental signal matching."""

from collections.abc import Sequence

from job_hunter.config.models import SignalRule
from job_hunter.scoring.normalization import contains_exact_term, contains_term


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

"""Conservative, term-local interpretation of vacancy evidence."""

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from enum import IntEnum
from functools import lru_cache

from job_hunter.config.models import SignalRule, TechnologyScoring
from job_hunter.domain.models import JobPosting
from job_hunter.scoring.normalization import canonical_technology, contains_term, normalize_text

_CLAUSE_BREAK = re.compile(r"[\n;!?]+|\.(?=\s|$)")
_NEGATED_BEFORE = re.compile(
    r"\b(?:no (?:prior )?(?:experience|knowledge|proficiency)(?: (?:with|of|in))?"
    r"|not required to (?:know|use)|(?:does|do) not require"
    r"|nao (?:e )?necessari[oa] (?:conhecer|saber|ter)"
    r"(?: (?:experiencia|conhecimento)(?: (?:com|em|de))?)?"
    r"|dispensa (?:experiencia|conhecimento)(?: (?:com|em|de))?)"
    r"(?: [\w.+#-]+(?:,| (?:or|and|ou|e)))*\s*$"
)
_NEGATED_AFTER = re.compile(
    r"^\s*(?:\(?\s*)(?:(?:experience|knowledge|proficiency)\s+)?"
    r"(?:(?:is|are|e)\s+)?(?:not (?:required|necessary|mandatory)"
    r"|nao (?:e )?(?:obrigatori[oa]|necessari[oa]|exigid[oa]))\b"
)
_OPTIONAL_BEFORE = re.compile(
    r"\b(?:nice to have|optional|preferred|bonus|diferencia(?:l|is)|desejavel|opcional)"
    r"(?: (?:experience|experiencia) (?:with|in|com|em))?\s*:?\s*$"
)
_OPTIONAL_AFTER = re.compile(
    r"^\s*\(?\s*(?:(?:is|are|e)\s+)?(?:a |um )?"
    r"(?:nice to have|nice-to-have|optional|preferred|plus|bonus|diferencial|desejavel|opcional)\b"
)
_REQUIRED_BEFORE = re.compile(
    r"\b(?:must (?:have|know|use)|requires?|mandatory|obrigatori[oa]|exigimos"
    r"|(?:minimum |mandatory )?requirements?:|requisitos?:)"
    r"(?: (?:prior )?(?:experience|knowledge|experiencia|conhecimento)"
    r"(?: (?:with|of|in|com|em|de))?)?"
    r"\s*:?\s*$"
)
_REQUIRED_AFTER = re.compile(
    r"^\s*\(?\s*(?:(?:experience|knowledge|proficiency)\s+)?"
    r"(?:(?:is|are|e)\s+)?(?:required|mandatory|obrigatori[oa]|exigid[oa])\b"
)
_NO_EXPERIENCE_AFTER = re.compile(r"^\s*(?:experience|knowledge|proficiency)\b")


class _Strength(IntEnum):
    OPTIONAL = 1
    MENTIONED = 2
    REQUIRED = 3


@dataclass(frozen=True, slots=True)
class TechnologyEvidence:
    mentioned: frozenset[str]
    stack_hints: frozenset[str]
    required: frozenset[str]


@lru_cache(maxsize=256)
def _term_pattern(terms: tuple[str, ...], exact: tuple[str, ...] = ()) -> re.Pattern[str]:
    escaped = [
        (term, f"(?i:{re.escape(term)})") for value in terms if (term := normalize_text(value))
    ]
    escaped.extend(
        (term, re.escape(term))
        for value in exact
        if (term := normalize_text(value, preserve_case=True))
    )
    # Consume the whole alias before interpreting its context (e.g. Spring Boot before Spring).
    choices = "|".join(pattern for _, pattern in sorted(escaped, key=lambda pair: -len(pair[0])))
    return re.compile(rf"(?<!\w)(?:{choices})(?!\w)" if choices else r"(?!)")


def _clauses(text: str, exclusions: Sequence[str] = ()) -> Iterator[str]:
    excluded = _term_pattern(tuple(exclusions))
    for clause in _CLAUSE_BREAK.split(text):
        normalized = normalize_text(clause, preserve_case=True)
        if normalized:
            yield excluded.sub(" ", normalized)


def _positive_mentions(clause: str, pattern: re.Pattern[str]) -> Iterator[_Strength]:
    for match in pattern.finditer(clause):
        before = clause[: match.start()].casefold().strip()
        after = clause[match.end() :].casefold().strip()
        if (
            _NEGATED_BEFORE.search(before)
            or _NEGATED_AFTER.match(after)
            or ((before.endswith(" no") or before == "no") and _NO_EXPERIENCE_AFTER.match(after))
        ):
            continue
        if _OPTIONAL_BEFORE.search(before) or _OPTIONAL_AFTER.match(after):
            yield _Strength.OPTIONAL
        elif _REQUIRED_BEFORE.search(before) or _REQUIRED_AFTER.match(after):
            yield _Strength.REQUIRED
        else:
            yield _Strength.MENTIONED


def technology_evidence(
    job: JobPosting, config: TechnologyScoring, exclusions: Sequence[str]
) -> TechnologyEvidence:
    aliases = config.aliases
    exact_aliases = config.case_sensitive_aliases
    strengths = {
        canonical_technology(technology, aliases, exact_aliases): _Strength.MENTIONED
        for technology in job.technologies
        if normalize_text(technology)
    }
    if job.primary_technology:
        strengths[canonical_technology(job.primary_technology, aliases, exact_aliases)] = (
            _Strength.REQUIRED
        )

    sections = [(job.title, False), (job.description, False)]
    sections.extend((requirement, True) for requirement in job.requirements)
    patterns = {
        name: _term_pattern(tuple(terms), tuple(exact_aliases.get(name, ())))
        for name, terms in aliases.items()
    }
    for text, structured in sections:
        for clause in _clauses(text, exclusions):
            for name, pattern in patterns.items():
                for strength in _positive_mentions(clause, pattern):
                    if structured and strength is _Strength.MENTIONED:
                        strength = _Strength.REQUIRED
                    strengths[name] = max(strengths.get(name, strength), strength)

    return TechnologyEvidence(
        mentioned=frozenset(strengths),
        stack_hints=frozenset(
            name for name, strength in strengths.items() if strength >= _Strength.MENTIONED
        ),
        required=frozenset(
            name for name, strength in strengths.items() if strength is _Strength.REQUIRED
        ),
    )


def requests_advanced_english(job: JobPosting, terms: Sequence[str]) -> bool:
    pattern = _term_pattern(tuple(terms))
    return any(
        strength is not _Strength.OPTIONAL
        for text in (job.title, job.description, *job.requirements)
        for clause in _clauses(text)
        for strength in _positive_mentions(clause, pattern)
    )


def has_job_fundamental(signal: SignalRule, job: JobPosting, exclusions: Sequence[str]) -> bool:
    texts: tuple[str, ...] = (job.title,)
    if not signal.title_only:
        texts += (job.description, *job.requirements, *job.technologies)
        if job.primary_technology:
            texts += (job.primary_technology,)
    if any(contains_term(text, term) for term in signal.excluded_terms for text in texts):
        return False
    pattern = _term_pattern(tuple(signal.terms), tuple(signal.case_sensitive_terms))
    return any(
        strength is not _Strength.OPTIONAL
        for text in texts
        for clause in _clauses(text, exclusions)
        for strength in _positive_mentions(clause, pattern)
    )

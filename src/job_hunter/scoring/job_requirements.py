"""Conservative interpretation of requirement scope in vacancy evidence.

A qualifier (required, optional, not required or explicitly excluded) reaches the
coordinated list it opens or closes, never another clause. A qualifier attached
to the term prevails over one inherited through the list. In structured
requirements, a heading item sets the default of the items that follow it.
"""

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from enum import IntEnum
from functools import lru_cache

from job_hunter.config.models import SignalRule, TechnologyScoring
from job_hunter.domain.models import JobPosting
from job_hunter.scoring.normalization import canonical_technology, contains_term, normalize_text


class MentionStrength(IntEnum):
    """Interpretation of one occurrence; only positive values are evidence."""

    EXCLUDED = -2
    NOT_REQUIRED = -1
    # The list around the term exceeds the analysed reach; no evidence either way.
    UNDETERMINED = 0
    OPTIONAL = 1
    MENTIONED = 2
    REQUIRED = 3


_CLAUSE_BREAK = re.compile(r"[\n;!?]+|\.(?=\s|$)")

_CONNECTOR = r"(?:and/or|e/ou|and|or|e|ou)"
_STOP_WORD = rf"(?:{_CONNECTOR}|is|are|sao|not|nao)"
_WORD = rf"(?!{_STOP_WORD}(?:\s|,|$))[\w.+#'-]+"
# A list item has at most three words and never a connector, verb or negation, so
# an item with its own predicate ends the list.
_ITEM = rf"{_WORD}(?: {_WORD}){{0,2}}"
_SEP = rf"(?:\s*,\s*(?:{_CONNECTOR}\s+)?|\s*/\s*|\s+{_CONNECTOR}\s+)"
# Bounded lists and context windows keep the cost linear on long clauses.
_MAX_ITEMS = 12
_WINDOW = 600
_NOUN = r"(?:experience|knowledge|proficiency|experiencia|conhecimento)"
_NOUN_PHRASE = rf"(?:prior\s+)?{_NOUN}(?:\s+(?:with|of|in|com|em|de))?"


@dataclass(frozen=True, slots=True)
class _Opening:
    """A qualifier before the term, attached to it or reaching it through a list."""

    local: re.Pattern[str]
    listed: re.Pattern[str]
    head: str


@dataclass(frozen=True, slots=True)
class _Closing:
    """A qualifier after the term, attached to it or reaching it through a list."""

    pattern: re.Pattern[str]
    tail: str


def _opening(qualifiers: str) -> _Opening:
    head = (
        rf"(?:^|[^\w])(?:{qualifiers})(?!\w)(?:\s+{_NOUN_PHRASE})?\s*:?\s*"
        rf"(?:{_NOUN_PHRASE}\s+)?"
    )
    return _Opening(
        local=re.compile(rf"{head}$"),
        listed=re.compile(rf"{head}(?:{_ITEM}{_SEP}){{1,{_MAX_ITEMS}}}$"),
        head=head,
    )


def _closing(qualifiers: str) -> _Closing:
    tail = rf"(?:{_NOUN}\s+)?(?:(?:is|are|e|sao)\s+)?(?:a\s+|um\s+)?(?:{qualifiers})(?!\w)"
    return _Closing(
        pattern=re.compile(
            rf"^(?P<items>(?:{_SEP}{_ITEM}){{0,{_MAX_ITEMS}}})\s*\(?\s*(?P<tail>{tail})"
        ),
        tail=tail,
    )


_EXCLUDED_BEFORE = _opening(
    r"not looking for|(?:we\s+)?(?:do not|don't|dont)\s+(?:use|work with)|this is not an?"
    r"|nao\s+(?:buscamos|procuramos|usamos|utilizamos|trabalhamos com)"
)
# "No experience with X is required": the closing "required" belongs to the negation.
_NO_NOUN_BEFORE = _opening(
    r"no\s+(?:prior\s+)?(?:experience|knowledge|proficiency)(?:\s+(?:with|of|in))?"
)
_NOT_REQUIRED_BEFORE = _opening(
    r"not required to (?:know|use)|(?:does|do) not require|not required(?=\s*:)"
    r"|nao (?:e )?necessari[oa] (?:conhecer|saber|ter)"
    r"|nao (?:exige|exigimos|requer)|nao obrigatori[oa]s?(?=\s*:)"
    r"|dispensa|sem (?:necessidade de )?(?:experiencia|conhecimento)(?: (?:com|em|de))?"
)
_NOT_REQUIRED_AFTER = _closing(
    r"not (?:required|necessary|mandatory|needed)"
    r"|nao (?:(?:e|sao) )?(?:obrigatori[oa]s?|necessari[oa]s?|exigid[oa]s?)"
)
# "No Java or Python experience": the negation and the noun enclose the list.
_SPLIT_NO_BEFORE = re.compile(rf"(?:^|[^\w])no\s+(?:{_ITEM}{_SEP}){{0,{_MAX_ITEMS}}}$")
_SPLIT_NO_AFTER = re.compile(
    rf"^(?:{_SEP}{_ITEM}){{0,{_MAX_ITEMS}}}\s+(?:prior\s+)?"
    r"(?:experience|knowledge|proficiency)(?!\w)"
)
_OPTIONAL_BEFORE = _opening(
    r"nice[ -]to[ -]haves?|optional|preferred(?: (?:qualifications|skills))?|preferably"
    r"|bonus(?: points)?(?: for)?|plus(?=\s*:)|a plus"
    r"|diferencia(?:l|is)|desejave(?:l|is)|opciona(?:l|is)"
)
_OPTIONAL_AFTER = _closing(
    r"nice to have|nice-to-have|optional|preferred|plus|bonus|diferencial"
    r"|desejave(?:l|is)|opciona(?:l|is)"
)
_REQUIRED_BEFORE = _opening(
    r"must[ -](?:have|know|use)s?|requires?|mandatory|obrigatori[oa]s?|exigimos|exige"
    r"|required(?: (?:skills|qualifications|experience|technologies))?(?=\s*:)"
    r"|(?:minimum |mandatory |basic )?(?:requirements?|qualifications)(?=\s*:)"
    r"|requisitos?(?: (?:obrigatorios|minimos|tecnicos))?(?=\s*:)|requisitos obrigatorios"
)
_REQUIRED_AFTER = _closing(
    r"required|mandatory|obrigatori[oa]s?|exigid[oa]s?|a must|essential"
    r"|essencia(?:l|is)|indispensave(?:l|is)"
)
_OPENINGS = (
    (MentionStrength.EXCLUDED, _EXCLUDED_BEFORE),
    (MentionStrength.NOT_REQUIRED, _NOT_REQUIRED_BEFORE),
    (MentionStrength.OPTIONAL, _OPTIONAL_BEFORE),
    (MentionStrength.REQUIRED, _REQUIRED_BEFORE),
)
_CLOSINGS = (
    (MentionStrength.NOT_REQUIRED, _NOT_REQUIRED_AFTER),
    (MentionStrength.OPTIONAL, _OPTIONAL_AFTER),
    (MentionStrength.REQUIRED, _REQUIRED_AFTER),
)
# Among qualifiers with the same reach, the most restrictive interpretation wins.
_PRECEDENCE = (
    MentionStrength.EXCLUDED,
    MentionStrength.NOT_REQUIRED,
    MentionStrength.OPTIONAL,
    MentionStrength.REQUIRED,
)
_SEP_SPLIT = re.compile(_SEP)
_SEP_KEEP = re.compile(f"({_SEP})")
# Normalised Portuguese "e" is both "and" and "is": only this connector can be a verb.
_VERB_CONNECTOR = re.compile(r"\s+e\s+")
_ITEM_ONLY = re.compile(rf"\s*{_ITEM}\s*")
# The overflow count uses the same qualifier vocabulary as the reach expressions.
_ANY_OPENING = re.compile(
    "|".join(f"(?:{opening.head})" for opening in (*(o for _, o in _OPENINGS), _NO_NOUN_BEFORE))
)
_ANY_CLOSING = re.compile(
    r"\s*\(?\s*(?:" + "|".join(f"(?:{closing.tail})" for _, closing in _CLOSINGS) + ")"
)
_SINGULAR_VERB = re.compile(r"(?<!\w)(?:is|e)(?!\w)")
_LIST_CONNECTORS = re.compile(rf"(?<![\w/])(?:{_CONNECTOR}|/)(?![\w/])")
_DISJUNCTIVE = frozenset({"or", "ou", "/", "and/or", "e/ou"})

_HEADINGS = (
    (
        re.compile(
            r"nice[ -]to[ -]haves?|(?:preferred|desired|bonus) (?:qualifications|skills)"
            r"|bonus(?: points)?|plus(?:es)?|diferencia(?:l|is)|desejave(?:l|is)"
            r"|requisitos desejaveis|opciona(?:l|is)"
        ),
        MentionStrength.OPTIONAL,
    ),
    (
        re.compile(r"not required|nao obrigatori[oa]s?|nao (?:e )?necessari[oa]s?"),
        MentionStrength.NOT_REQUIRED,
    ),
    (
        re.compile(
            r"(?:minimum |basic |mandatory )?(?:requirements|qualifications)"
            r"|required(?: (?:skills|qualifications|experience|technologies))?"
            r"|must[ -]haves?|requisitos?(?: (?:obrigatorios|minimos|tecnicos))?"
            r"|obrigatori[oa]s?"
        ),
        MentionStrength.REQUIRED,
    ),
    (
        # Known neutral sections restore the structured default.
        re.compile(
            r"responsibilities|what you(?: will|'ll) do|about (?:the role|you|us)|benefits"
            r"|perks|what we offer|(?:our|tech) stack|responsabilidades|atividades"
            r"|atribuicoes|o que voce vai fazer|sobre (?:a vaga|voce|nos)|beneficios"
            r"|o que oferecemos|nossa stack"
        ),
        MentionStrength.REQUIRED,
    ),
)
_BULLET = re.compile(r"^[\s*\-\u2022\u00b7]+")


class _Reach(IntEnum):
    INHERITED = 1
    LOCAL = 2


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


def term_pattern(terms: Sequence[str]) -> re.Pattern[str]:
    """Case-insensitive pattern for whole occurrences of the given terms."""

    return _term_pattern(tuple(terms))


def _clauses(text: str, exclusions: Sequence[str] = ()) -> Iterator[str]:
    excluded = _term_pattern(tuple(exclusions))
    for clause in _CLAUSE_BREAK.split(text):
        normalized = normalize_text(clause, preserve_case=True)
        if normalized:
            yield excluded.sub(" ", normalized)


def _opening_reach(opening: _Opening, before: str) -> _Reach | None:
    if opening.local.search(before):
        return _Reach.LOCAL
    if opening.listed.search(before):
        return _Reach.INHERITED
    return None


def _closing_reach(closing: _Closing, after: str) -> _Reach | None:
    """A closing qualifier reaches earlier items only with plural or disjunctive grammar."""

    match = closing.pattern.match(after)
    if match is None:
        return None
    items = match["items"]
    if not items.strip():
        return _Reach.LOCAL
    connectors = _LIST_CONNECTORS.findall(items)
    if not _SINGULAR_VERB.search(match["tail"]) or (
        connectors and all(item in _DISJUNCTIVE for item in connectors)
    ):
        return _Reach.INHERITED
    return None


def _list_items(parts: Sequence[str]) -> int:
    """Number of leading parts that are plain list items."""

    count = 0
    for part in parts:
        if not _ITEM_ONLY.fullmatch(part):
            break
        count += 1
    return count


def _plain_before(before: str, *, cut: bool) -> int | None:
    """Plain parts between the nearest opening qualifier (or edge) and the term.

    Parts are inspected outward from the term and the walk stops at the limit.
    None means the run reaches a cut window edge, so its extent is unknown.
    """

    parts = _SEP_SPLIT.split(before)
    if len(parts) < 2 or parts[-1].strip():
        return 0
    count = 0
    for part in reversed(parts[:-1]):
        # A part holding an opening qualifier also holds the first item: not plain.
        if _ANY_OPENING.search(part) or not _ITEM_ONLY.fullmatch(part):
            return count
        count += 1
        if count >= _MAX_ITEMS:
            return count
    return None if cut else count


def _plain_after(after: str, *, cut: bool) -> int | None:
    """Plain parts between the term and the nearest closing qualifier (or edge)."""

    pieces = _SEP_KEEP.split(after)
    # pieces alternate: text, separator, text, separator, ...
    if len(pieces) < 3 or pieces[0].strip():
        return 0
    count = 0
    for index in range(2, len(pieces), 2):
        part, separator = pieces[index], pieces[index - 1]
        if (tail := _ANY_CLOSING.search(part)) is not None:
            if part[: tail.start()].strip() or not _VERB_CONNECTOR.fullmatch(separator):
                # The qualifier shares the part with an item or follows a real
                # separator: it only ends the run.
                return count
            # "tool9 e obrigatorio": the separator was the verb, so the previous
            # item shares the qualifier and is not plain.
            return max(count - 1, 0)
        if not _ITEM_ONLY.fullmatch(part):
            return count
        count += 1
        # One extra part may still be a verb-led qualifier that lowers the count.
        if count > _MAX_ITEMS:
            return count
    return None if cut else count


def _overflows(before: str, after: str, *, cut_before: bool, cut_after: bool) -> bool:
    """Whether the list around the term may extend beyond the analysed reach.

    Plain parts contiguous to the occurrence are counted on both sides together,
    up to the nearest qualifier recognised by the reach expressions; an item
    sharing its part with a qualifier is not plain. Splitting keeps this linear.
    """

    preceding = _plain_before(before, cut=cut_before)
    following = _plain_after(after, cut=cut_after)
    if preceding is None or following is None:
        return True
    return preceding + following >= _MAX_ITEMS


def _context(clause: str, start: int, end: int) -> tuple[str, str, bool]:
    """Bounded context around one occurrence and whether its list may exceed it."""

    before = clause[max(0, start - _WINDOW) : start].casefold()
    after = clause[end : end + _WINDOW].casefold()
    cut_before, cut_after = start > _WINDOW, len(clause) - end > _WINDOW
    if cut_before:
        before = before.partition(" ")[2]
    if cut_after:
        after = after.rpartition(" ")[0]
    return before, after, _overflows(before, after, cut_before=cut_before, cut_after=cut_after)


def _classify(clause: str, pattern: re.Pattern[str]) -> Iterator[MentionStrength]:
    for match in pattern.finditer(clause):
        before, after, overflow = _context(clause, match.start(), match.end())
        found: dict[_Reach, set[MentionStrength]] = {reach: set() for reach in _Reach}
        for strength, opening in _OPENINGS:
            if (reach := _opening_reach(opening, before)) is not None:
                found[reach].add(strength)
        no_noun = _opening_reach(_NO_NOUN_BEFORE, before)
        split_no = bool(_SPLIT_NO_BEFORE.search(before) and _SPLIT_NO_AFTER.match(after))
        if no_noun is not None:
            found[no_noun].add(MentionStrength.NOT_REQUIRED)
        if split_no:
            found[_Reach.LOCAL].add(MentionStrength.NOT_REQUIRED)
        # A closing "required" may be the predicate of a negation: not trusted when the
        # negation encloses the term or may lie beyond the analysed reach.
        distrust_required = no_noun is not None or split_no or overflow
        for strength, closing in _CLOSINGS:
            if distrust_required and strength is MentionStrength.REQUIRED:
                continue
            if (reach := _closing_reach(closing, after)) is not None:
                found[reach].add(strength)
        # Under overflow an inherited qualifier may be incomplete: only a local one counts.
        if overflow and not found[_Reach.LOCAL]:
            yield MentionStrength.UNDETERMINED
            continue
        qualifiers = found[_Reach.LOCAL] or found[_Reach.INHERITED]
        yield next((item for item in _PRECEDENCE if item in qualifiers), MentionStrength.MENTIONED)


def _heading_mode(item: str) -> MentionStrength | None:
    """Default set by a structured heading item; None when the item is not a heading."""

    text = _BULLET.sub("", normalize_text(item)).strip()
    title = text.rstrip(": ")
    for pattern, mode in _HEADINGS:
        if pattern.fullmatch(title):
            return mode
    return MentionStrength.REQUIRED if text.endswith(":") else None


def mention_strengths(
    texts: Sequence[str],
    terms: re.Pattern[str],
    *,
    structured: bool,
    exclusions: Sequence[str] = (),
) -> Iterator[MentionStrength]:
    """Classify every occurrence of ``terms`` in ``texts``.

    Free text keeps each qualifier inside its clause and never promotes a mention.
    Structured requirement items are required by default; a heading item changes
    the default of the items after it, and a qualifier in the item itself prevails.
    """

    default = MentionStrength.REQUIRED if structured else MentionStrength.MENTIONED
    for text in texts:
        if structured and (heading := _heading_mode(text)) is not None:
            default = heading
        for clause in _clauses(text, exclusions):
            for strength in _classify(clause, terms):
                yield default if strength is MentionStrength.MENTIONED else strength


def _any_evidence(
    free_text: Sequence[str],
    requirements: Sequence[str],
    terms: re.Pattern[str],
    exclusions: Sequence[str],
) -> bool:
    return any(
        strength >= MentionStrength.MENTIONED
        for texts, structured in ((free_text, False), (requirements, True))
        for strength in mention_strengths(
            texts, terms, structured=structured, exclusions=exclusions
        )
    )


def technology_evidence(
    job: JobPosting, config: TechnologyScoring, exclusions: Sequence[str]
) -> TechnologyEvidence:
    aliases = config.aliases
    exact_aliases = config.case_sensitive_aliases
    strengths = {
        canonical_technology(technology, aliases, exact_aliases): MentionStrength.MENTIONED
        for technology in job.technologies
        if normalize_text(technology)
    }
    if job.primary_technology:
        strengths[canonical_technology(job.primary_technology, aliases, exact_aliases)] = (
            MentionStrength.REQUIRED
        )

    sections = (((job.title, job.description), False), (job.requirements, True))
    for name, terms in aliases.items():
        pattern = _term_pattern(tuple(terms), tuple(exact_aliases.get(name, ())))
        for texts, structured in sections:
            for strength in mention_strengths(
                texts, pattern, structured=structured, exclusions=exclusions
            ):
                if strength > 0:
                    strengths[name] = max(strengths.get(name, strength), strength)

    return TechnologyEvidence(
        mentioned=frozenset(strengths),
        stack_hints=frozenset(
            name for name, strength in strengths.items() if strength >= MentionStrength.MENTIONED
        ),
        required=frozenset(
            name for name, strength in strengths.items() if strength is MentionStrength.REQUIRED
        ),
    )


def requests_advanced_english(job: JobPosting, terms: Sequence[str]) -> bool:
    return _any_evidence(
        (job.title, job.description), job.requirements, _term_pattern(tuple(terms)), ()
    )


def has_job_fundamental(signal: SignalRule, job: JobPosting, exclusions: Sequence[str]) -> bool:
    free_text: tuple[str, ...] = (job.title,)
    requirements: Sequence[str] = ()
    if not signal.title_only:
        free_text += (job.description, *job.technologies)
        if job.primary_technology:
            free_text += (job.primary_technology,)
        requirements = job.requirements
    if any(
        contains_term(text, term)
        for term in signal.excluded_terms
        for text in (*free_text, *requirements)
    ):
        return False
    pattern = _term_pattern(tuple(signal.terms), tuple(signal.case_sensitive_terms))
    return _any_evidence(free_text, requirements, pattern, exclusions)

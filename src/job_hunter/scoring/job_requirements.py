"""Conservative interpretation of requirement scope in vacancy evidence.

Each clause is read once into a single structure of segments, separators and
qualifiers. A qualifier (required, optional, not required or explicitly
excluded) reaches the whole coordinated list it opens or closes, never another
clause; a qualifier attached to the term prevails over one inherited through
the list. In structured requirements, a heading item sets the default of the
items that follow it.
"""

import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from enum import Enum, IntEnum
from functools import lru_cache
from heapq import merge

from job_hunter.config.models import SignalRule, TechnologyScoring
from job_hunter.domain.models import JobPosting
from job_hunter.scoring.normalization import canonical_technology, contains_term, normalize_text


class MentionStrength(IntEnum):
    """Interpretation of one occurrence; only positive values are evidence."""

    EXCLUDED = -2
    NOT_REQUIRED = -1
    # A positive qualifier separated from the list ("Python, required"): it is not
    # evidence and is never promoted, so ambiguity never becomes an obligation.
    AMBIGUOUS = 0
    OPTIONAL = 1
    MENTIONED = 2
    REQUIRED = 3


_CLAUSE_BREAK = re.compile(r"[\n;!?]+|\.(?=\s|$)")

# Qualifier vocabulary: the only definition of what opens or closes a list.
_NOUN = r"(?:experience|knowledge|proficiency|experiencia|conhecimento)"
_NOUN_PHRASE = rf"(?:prior\s+)?{_NOUN}(?:\s+(?:with|of|in|com|em|de))?"
_OPENING_QUALIFIERS = {
    "excluded": r"not looking for|(?:we\s+)?(?:do not|don't|dont)\s+(?:use|work with)"
    r"|this is not an?|nao\s+(?:buscamos|procuramos|usamos|utilizamos|trabalhamos com)",
    # "No experience with X is required": the closing "required" belongs to the negation.
    "no_noun": r"no\s+(?:prior\s+)?(?:experience|knowledge|proficiency)(?:\s+(?:with|of|in))?",
    "not_required": r"not required to (?:know|use)|(?:does|do) not require|not required(?=\s*:)"
    r"|nao (?:e )?necessari[oa] (?:conhecer|saber|ter)|nao (?:exige|exigimos|requer)"
    r"|nao obrigatori[oa]s?(?=\s*:)|dispensa"
    r"|sem (?:necessidade de )?(?:experiencia|conhecimento)(?: (?:com|em|de))?",
    "optional": r"nice[ -]to[ -]haves?|optional|preferred(?: (?:qualifications|skills))?"
    r"|preferably|bonus(?: points)?(?: for)?|plus(?=\s*:)|a plus"
    r"|diferencia(?:l|is)|desejave(?:l|is)|opciona(?:l|is)",
    "required": r"must[ -](?:have|know|use)s?|requires?|mandatory|obrigatori[oa]s?|exigimos|exige"
    r"|required(?: (?:skills|qualifications|experience|technologies))?(?=\s*:)"
    r"|(?:minimum |mandatory |basic )?(?:requirements?|qualifications)(?=\s*:)"
    r"|requisitos?(?: (?:obrigatorios|minimos|tecnicos))?(?=\s*:)|requisitos obrigatorios",
    # "No Java or Python experience": valid only when a noun closes the list.
    "split_no": r"no",
}
_CLOSING_QUALIFIERS = {
    "not_required": r"not (?:required|necessary|mandatory|needed)"
    r"|nao (?:(?:e|sao) )?(?:obrigatori[oa]s?|necessari[oa]s?|exigid[oa]s?)",
    "optional": r"nice to have|nice-to-have|optional|preferred|plus|bonus|diferencial"
    r"|desejave(?:l|is)|opciona(?:l|is)",
    "required": r"required|mandatory|obrigatori[oa]s?|exigid[oa]s?|a must|essential"
    r"|essencia(?:l|is)|indispensave(?:l|is)",
}
_STRENGTHS = {
    "excluded": MentionStrength.EXCLUDED,
    "no_noun": MentionStrength.NOT_REQUIRED,
    "not_required": MentionStrength.NOT_REQUIRED,
    "split_no": MentionStrength.NOT_REQUIRED,
    "optional": MentionStrength.OPTIONAL,
    "required": MentionStrength.REQUIRED,
}
_OPENING = re.compile(
    r"(?<!\w)(?:"
    + "|".join(f"(?P<o_{name}>{value})" for name, value in _OPENING_QUALIFIERS.items())
    + rf")(?!\w)(?:\s+{_NOUN_PHRASE})?\s*:?\s*(?:{_NOUN_PHRASE}\s+)?",
    re.IGNORECASE,
)
_CLOSING = re.compile(
    rf"(?<!\w)\(?\s*(?P<noun>{_NOUN}\s+)?(?:(?P<verb>is|are|e|sao)\s+)?(?:a\s+|um\s+)?(?:"
    + "|".join(f"(?P<c_{name}>{value})" for name, value in _CLOSING_QUALIFIERS.items())
    + r")(?!\w)",
    re.IGNORECASE,
)
_SINGULAR = re.compile(r"(?<!\w)(?:is|e)(?!\w)", re.IGNORECASE)
# Separators of a coordinated list; "e" is also the normalised Portuguese "is".
_CONNECTOR = r"(?:and/or|e/ou|and|or|e|ou)"
_TOKEN = re.compile(
    rf"(?P<sep>\s*,\s*(?:{_CONNECTOR}\s+)?|\s*/\s*|\s+{_CONNECTOR}\s+)"
    r"|(?P<word>[\w.+#'-]+)|(?P<space>\s+)|(?P<other>.)",
    re.IGNORECASE,
)
_STOP_WORDS = frozenset({"is", "are", "sao", "not", "nao"})
_NOUNS = frozenset({"experience", "knowledge", "proficiency"})
_DISJUNCTIVE = frozenset({"or", "ou", "/", "and/or", "e/ou"})
_MAX_ITEM_WORDS = 3
# Among qualifiers with the same reach, the most restrictive interpretation wins.
_PRECEDENCE = (
    MentionStrength.EXCLUDED,
    MentionStrength.NOT_REQUIRED,
    MentionStrength.OPTIONAL,
    MentionStrength.REQUIRED,
)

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
_BULLET = re.compile(r"^[\s*\-•·]+")


@dataclass(frozen=True, slots=True)
class TechnologyEvidence:
    mentioned: frozenset[str]
    stack_hints: frozenset[str]
    required: frozenset[str]


class _Kind(Enum):
    SEGMENT = "segment"
    SEPARATOR = "separator"
    QUALIFIER = "qualifier"
    BREAK = "break"


@dataclass(slots=True)
class _Opening:
    strength: MentionStrength
    family: str


@dataclass(slots=True)
class _Closing:
    strength: MentionStrength
    plural: bool
    noun: bool
    ambiguous: bool = False


@dataclass(slots=True)
class _Element:
    """One node of the clause structure."""

    kind: _Kind
    # segment: words in order, with the indexes of the term occurrences among them
    words: list[str] = field(default_factory=list)
    terms: list[int] = field(default_factory=list)
    # separator: connector word, if any ("," and "/" carry none and "/" respectively)
    connector: str | None = None
    comma: bool = False
    # qualifier: roles it may play
    opening: _Opening | None = None
    closing: _Closing | None = None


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


def _qualifier_spans(
    clause: str, terms: list[tuple[int, int]]
) -> dict[int, tuple[int, _Opening | None, _Closing | None]]:
    """Qualifier spans by start, merging overlapping opening and closing matches."""

    openings: list[tuple[int, int, _Opening | None, _Closing | None]] = []
    closings: list[tuple[int, int, _Opening | None, _Closing | None]] = []
    for match in _OPENING.finditer(clause):
        family = next(name[2:] for name, value in match.groupdict().items() if value)
        openings.append((match.start(), match.end(), _Opening(_STRENGTHS[family], family), None))
    for match in _CLOSING.finditer(clause):
        family = next(
            name[2:] for name, value in match.groupdict().items() if value and name[:2] == "c_"
        )
        closings.append(
            (
                match.start(),
                match.end(),
                None,
                _Closing(
                    _STRENGTHS[family],
                    plural=not _SINGULAR.search(match[0]),
                    noun=match["noun"] is not None,
                ),
            )
        )
    merged: dict[int, tuple[int, _Opening | None, _Closing | None]] = {}
    last_start = -1
    term = 0
    # Both match streams and the terms are already ordered: one linear merge.
    for start, end, opening, closing in merge(
        openings, closings, key=lambda item: (item[0], -item[1])
    ):
        while term < len(terms) and terms[term][1] <= start:
            term += 1
        if term < len(terms) and terms[term][0] < end:
            continue  # a qualifier never overlaps a term occurrence
        if last_start >= 0 and start < merged[last_start][0]:
            previous_end, previous_opening, previous_closing = merged[last_start]
            merged[last_start] = (
                max(previous_end, end),
                previous_opening or opening,
                previous_closing or closing,
            )
            continue
        merged[start] = (end, opening, closing)
        last_start = start
    return merged


def _structure(clause: str, pattern: re.Pattern[str]) -> list[_Element]:
    """Read the clause once into segments, separators, qualifiers and breaks."""

    term_spans = [(match.start(), match.end()) for match in pattern.finditer(clause)]
    term_ends = dict(term_spans)
    qualifiers = _qualifier_spans(clause, term_spans)
    # Terms and qualifiers are disjoint and ordered: their starts merge linearly.
    boundaries = list(merge(term_ends, qualifiers))
    cursor = 0
    elements: list[_Element] = []

    def segment() -> _Element:
        if not elements or elements[-1].kind is not _Kind.SEGMENT:
            elements.append(_Element(_Kind.SEGMENT))
        return elements[-1]

    position = 0
    while position < len(clause):
        if position in term_ends:
            current = segment()
            current.terms.append(len(current.words))
            current.words.append(clause[position : term_ends[position]].casefold())
            position = term_ends[position]
            continue
        if position in qualifiers:
            end, opening, closing = qualifiers[position]
            elements.append(_Element(_Kind.QUALIFIER, opening=opening, closing=closing))
            position = end
            continue
        # A token never crosses the start of a term or qualifier.
        while cursor < len(boundaries) and boundaries[cursor] <= position:
            cursor += 1
        limit = boundaries[cursor] if cursor < len(boundaries) else len(clause)
        token = _TOKEN.match(clause, position, limit)
        assert token is not None and token.end() > position
        text = token[0]
        if token["sep"] is not None:
            connector = text.strip(" ,").casefold() or None
            elements.append(_Element(_Kind.SEPARATOR, connector=connector, comma="," in text))
        elif token["word"] is not None:
            word = text.casefold()
            if word in _STOP_WORDS:
                elements.append(_Element(_Kind.BREAK))
            else:
                segment().words.append(word)
        elif token["other"] is not None:
            elements.append(_Element(_Kind.BREAK))
        position = token.end()
    return elements


def _is_item(element: _Element) -> bool:
    return element.kind is _Kind.SEGMENT and len(element.words) <= _MAX_ITEM_WORDS


def _classify(clause: str, pattern: re.Pattern[str]) -> Iterator[MentionStrength]:
    """Classify each occurrence from one structure, in two linear passes."""

    elements = _structure(clause, pattern)
    count = len(elements)

    # Pass 1, right to left: the closing qualifier reaching the end of each segment, the
    # connectors crossed on the way, and whether a noun ends the list.
    closings: dict[int, tuple[_Closing, bool, tuple[str, ...]]] = {}
    noun_end: dict[int, bool] = {}
    for index in range(count - 1, -1, -1):
        element = elements[index]
        if element.kind is not _Kind.SEGMENT:
            continue
        following = elements[index + 1] if index + 1 < count else None
        after = elements[index + 2] if index + 2 < count else None
        noun_end[index] = bool(element.words) and element.words[-1] in _NOUNS
        if following is not None and following.kind is _Kind.QUALIFIER:
            if following.closing is not None:
                closings[index] = (following.closing, True, ())
                noun_end[index] = noun_end[index] or following.closing.noun
        elif following is not None and following.kind is _Kind.SEPARATOR and after is not None:
            if after.kind is _Kind.QUALIFIER and after.closing is not None:
                if after.closing.strength is MentionStrength.REQUIRED:
                    # "Python, required": a positive qualifier after a separator is
                    # ambiguous and never creates an obligation.
                    separated = _Closing(
                        after.closing.strength, plural=True, noun=False, ambiguous=True
                    )
                    closings[index] = (separated, True, ())
                elif following.comma and not following.connector:
                    # "Kotlin, a plus": a restrictive qualifier after a comma applies.
                    closings[index] = (after.closing, True, ())
            elif _is_item(after):
                connector = (following.connector,) if following.connector else ()
                if index + 2 in closings:
                    reached, _, crossed = closings[index + 2]
                    closings[index] = (reached, False, connector + crossed)
                noun_end[index] = noun_end[index] or noun_end.get(index + 2, False)

    # Pass 2, left to right: the opening qualifier reaching the start of each
    # segment (it depends only on segments already visited), then classification.
    openings: dict[int, tuple[_Opening, bool]] = {}
    for index, element in enumerate(elements):
        if element.kind is not _Kind.SEGMENT:
            continue
        previous = elements[index - 1] if index else None
        if previous is not None and previous.kind is _Kind.QUALIFIER and previous.opening:
            openings[index] = (previous.opening, True)
        elif (
            previous is not None
            and previous.kind is _Kind.SEPARATOR
            and index >= 2
            and _is_item(elements[index - 2])
            and index - 2 in openings
        ):
            openings[index] = (openings[index - 2][0], False)
        last = len(element.words) - 1
        for position in element.terms:
            local: set[MentionStrength] = set()
            inherited: set[MentionStrength] = set()
            absorbs_required = False
            if position == 0 and index in openings:
                opening, is_local = openings[index]
                if opening.family != "split_no" or noun_end.get(index, False):
                    (local if is_local else inherited).add(opening.strength)
                    absorbs_required = opening.family in {"no_noun", "split_no"}
            ends_segment = position == last or (
                position == last - 1 and element.words[last] in _NOUNS
            )
            ambiguous = False
            if ends_segment and index in closings:
                closing, is_local, crossed = closings[index]
                reaches = (
                    (is_local and position == last)
                    or closing.plural
                    or bool(crossed and all(item in _DISJUNCTIVE for item in crossed))
                )
                if absorbs_required and closing.strength is MentionStrength.REQUIRED:
                    reaches = False
                if reaches and closing.ambiguous:
                    ambiguous = True
                elif reaches:
                    (local if is_local and position == last else inherited).add(closing.strength)
            qualifiers = local or inherited
            if not qualifiers and ambiguous:
                yield MentionStrength.AMBIGUOUS
                continue
            yield next(
                (item for item in _PRECEDENCE if item in qualifiers), MentionStrength.MENTIONED
            )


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


def requires_relocation(job: JobPosting, terms: Sequence[str], negations: Sequence[str]) -> bool:
    """Whether a clause states a configured relocation obligation without negation.

    The list analyzer above is not used: it reads "No relocation required." and,
    in requirements, "Relocation assistance available." as obligations. Here a
    configured phrase must state the obligation itself, and any configured
    negation word in the same clause discards it, so doubt stays unknown.
    """

    return any(
        any(contains_term(clause, term) for term in terms)
        and not any(contains_term(clause, word) for word in negations)
        for text in (job.title, job.description, *job.requirements)
        for clause in _clauses(text)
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

"""Combinatorial check of list reach against an independent model of plan decision 4.

Terms are fictitious. The model states the plan, not the implementation: an
opening qualifier reaches up to 12 intermediate items before the term and a
closing one up to 12 after it (beyond the adjacent term only with plural or
disjunctive grammar); plain parts are counted on both sides, an item sharing
its part with a qualifier is not plain, and 12 plain parts overflow. Under
overflow only a local qualifier counts and a closing "required" is ignored. A
qualifier attached by a comma ("..., required") closes no list: it only ends the
run of plain parts.
"""

import itertools

import pytest

from job_hunter.scoring.job_requirements import MentionStrength, mention_strengths, term_pattern

LIMIT = 12
COUNTS = (0, 1, 2, 10, 11, 12, 13)
PRECEDENCE = (
    MentionStrength.EXCLUDED,
    MentionStrength.NOT_REQUIRED,
    MentionStrength.OPTIONAL,
    MentionStrength.REQUIRED,
)
# opening text -> (strength, encloses a closing "required" as its own predicate)
OPENINGS_EN = {
    "": (None, False),
    "Nice to have:": (MentionStrength.OPTIONAL, False),
    "Requirements:": (MentionStrength.REQUIRED, False),
    "No experience with": (MentionStrength.NOT_REQUIRED, True),
    "We do not use": (MentionStrength.EXCLUDED, False),
    "Requires": (MentionStrength.REQUIRED, False),
    "Bonus points for": (MentionStrength.OPTIONAL, False),
}
OPENINGS_PT = {
    "": (None, False),
    "Diferenciais:": (MentionStrength.OPTIONAL, False),
    "Requisitos obrigatórios:": (MentionStrength.REQUIRED, False),
    "Dispensa experiência com": (MentionStrength.NOT_REQUIRED, False),
    "Não utilizamos": (MentionStrength.EXCLUDED, False),
}
# closing text -> (strength, plural or verbless)
CLOSINGS_EN = {
    "": (None, True),
    "are required": (MentionStrength.REQUIRED, True),
    "are not required": (MentionStrength.NOT_REQUIRED, True),
    "is a plus": (MentionStrength.OPTIONAL, False),
    "is required": (MentionStrength.REQUIRED, False),
    ", required": (None, True),
}
CLOSINGS_PT = {
    "": (None, True),
    "são obrigatórios": (MentionStrength.REQUIRED, True),
    "não são obrigatórios": (MentionStrength.NOT_REQUIRED, True),
    "é desejável": (MentionStrength.OPTIONAL, False),
    "é obrigatório": (MentionStrength.REQUIRED, False),
    ", obrigatório": (None, True),
}


def _text(opening: str, before: int, after: int, closing: str, last_connector: str) -> str:
    sequence = (
        [f"left{i}" for i in range(before)] + ["Python"] + [f"right{i}" for i in range(after)]
    )
    body = ", ".join(sequence[:-1])
    body = f"{body}{last_connector}{sequence[-1]}" if body else sequence[-1]
    text = " ".join(part for part in (opening, body) if part)
    if closing.startswith(","):
        return f"{text}{closing}"
    return f"{text} {closing}" if closing else text


def _expected(
    opening: tuple[MentionStrength | None, bool],
    closing: tuple[MentionStrength | None, bool],
    before: int,
    after: int,
    disjunctive: bool,
    structured: bool,
) -> MentionStrength:
    opened, encloses_required = opening
    closed, plural = closing
    plain_before = max(before - 1, 0) if opened is not None else before
    plain_after = max(after - 1, 0) if closed is not None else after
    overflow = plain_before + plain_after >= LIMIT
    local: set[MentionStrength] = set()
    inherited: set[MentionStrength] = set()
    if opened is not None and before <= LIMIT:
        (local if before == 0 else inherited).add(opened)
    ignore_required = overflow or (encloses_required and before <= LIMIT)
    trusted = not (ignore_required and closed is MentionStrength.REQUIRED)
    if closed is not None and after <= LIMIT and trusted:
        if after == 0:
            local.add(closed)
        elif plural or disjunctive:
            inherited.add(closed)
    if overflow and not local:
        return MentionStrength.UNDETERMINED
    qualifiers = local or inherited
    default = MentionStrength.REQUIRED if structured else MentionStrength.MENTIONED
    return next((item for item in PRECEDENCE if item in qualifiers), default)


def _cases() -> list[tuple[str, bool, MentionStrength]]:
    cases = []
    for openings, closings, connectors in (
        (OPENINGS_EN, CLOSINGS_EN, (", ", " or ")),
        (OPENINGS_PT, CLOSINGS_PT, (", ", " e ", " ou ")),
    ):
        for opening, closing, before, after, connector, structured in itertools.product(
            openings, closings, COUNTS, COUNTS, connectors, (False, True)
        ):
            disjunctive = connector.strip() in {"or", "ou"}
            cases.append(
                (
                    _text(opening, before, after, closing, connector),
                    structured,
                    _expected(
                        openings[opening], closings[closing], before, after, disjunctive, structured
                    ),
                )
            )
    return cases


def test_list_reach_matches_the_plan_model_in_every_combination() -> None:
    pattern = term_pattern(["python"])
    mismatches = [
        (text, structured, expected.name, [item.name for item in actual])
        for text, structured, expected in _cases()
        if (actual := list(mention_strengths([text], pattern, structured=structured))) != [expected]
    ]

    assert not mismatches, mismatches[:10]


@pytest.mark.parametrize("count", [1, 2, 3])
def test_short_lists_keep_their_qualifiers(count: int) -> None:
    pattern = term_pattern(["python"])
    items = ", ".join(f"tool{i}" for i in range(count))

    def strength(text: str) -> list[MentionStrength]:
        return list(mention_strengths([text], pattern, structured=True))

    assert strength(f"Nice to have: {items}, Python") == [MentionStrength.OPTIONAL]
    assert strength(f"Python, {items} are not required") == [MentionStrength.NOT_REQUIRED]
    assert strength(f"We do not use {items} or Python") == [MentionStrength.EXCLUDED]
    assert strength(f"{items}, Python") == [MentionStrength.REQUIRED]
    assert strength(f"Diferenciais: {items}, Python") == [MentionStrength.OPTIONAL]

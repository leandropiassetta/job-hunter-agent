"""Combinatorial check of requirement scope against the independent model."""

import itertools

from tests.requirement_scope_model import (
    CLOSINGS,
    OPENINGS,
    Case,
    plain_items,
)

from job_hunter.scoring.job_requirements import mention_strengths, term_pattern

COUNTS = (0, 1, 2, 12, 13, 60)
LAST_SEPARATORS = (", ", " or ", " e ")


def test_every_combination_matches_the_model() -> None:
    pattern = term_pattern(["python"])
    mismatches = []
    for opening, closing, before, after, last, structured in itertools.product(
        OPENINGS, CLOSINGS, COUNTS, COUNTS, LAST_SEPARATORS, (False, True)
    ):
        gaps = before + after
        separators = (", ",) * (gaps - 1) + (last,) if gaps else ()
        case = Case(
            opening, closing, plain_items(before, "left"), plain_items(after, "right"), separators
        )
        actual = list(mention_strengths([case.text()], pattern, structured=structured))
        if actual != [case.expected(structured=structured)]:
            mismatches.append((case.text(), structured, [item.name for item in actual]))

    assert not mismatches, mismatches[:10]


def test_combination_count_is_stable() -> None:
    assert len(OPENINGS) * len(CLOSINGS) * len(COUNTS) ** 2 * len(LAST_SEPARATORS) * 2 == 28512

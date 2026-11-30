"""Seeded random check of requirement scope against the independent model."""

import random

import pytest
from tests.requirement_scope_model import random_case

from job_hunter.scoring.job_requirements import mention_strengths, term_pattern


@pytest.mark.parametrize(("seed", "samples", "max_items"), [(16, 3000, 14), (2026, 1000, 60)])
def test_random_lists_match_the_model(seed: int, samples: int, max_items: int) -> None:
    rng = random.Random(seed)
    pattern = term_pattern(["python"])
    mismatches = []
    for _ in range(samples):
        case = random_case(rng, max_items)
        structured = rng.random() < 0.5
        actual = list(mention_strengths([case.text()], pattern, structured=structured))
        if actual != [case.expected(structured=structured)]:
            mismatches.append((case.text(), structured, [item.name for item in actual]))

    assert not mismatches, mismatches[:5]

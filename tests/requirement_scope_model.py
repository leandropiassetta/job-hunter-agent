"""Independent reference model of requirement scope, written from the plan.

Fictitious lists only. The model states the rule of decisions 4 and 11 of
docs/superpowers/plans/2026-11-30-scoring-requirement-scope.md without reading
the implementation: an opening qualifier reaches every item after it and a
closing one every item before it (beyond the adjacent term only with plural or
verbless grammar or disjunctive connectors); a local qualifier prevails over an
inherited one; the most restrictive qualifier wins among equals; a closing
"required" is the predicate of a "No experience with" negation; a restrictive
qualifier after a comma applies, while a positive one after a separator is
ambiguous: it is never evidence nor promoted, unless another qualifier applies.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from job_hunter.scoring.job_requirements import MentionStrength

PRECEDENCE = (
    MentionStrength.EXCLUDED,
    MentionStrength.NOT_REQUIRED,
    MentionStrength.OPTIONAL,
    MentionStrength.REQUIRED,
)
DISJUNCTIVE = frozenset({"or", "ou", "/"})


@dataclass(frozen=True)
class Opening:
    text: str
    strength: MentionStrength | None
    encloses_required: bool = False


@dataclass(frozen=True)
class Closing:
    text: str
    strength: MentionStrength | None
    plural: bool = True
    after_comma: bool = False


OPENINGS = (
    Opening("", None),
    Opening("Nice to have:", MentionStrength.OPTIONAL),
    Opening("Requirements:", MentionStrength.REQUIRED),
    Opening("Requires", MentionStrength.REQUIRED),
    Opening("Bonus points for", MentionStrength.OPTIONAL),
    Opening("No experience with", MentionStrength.NOT_REQUIRED, encloses_required=True),
    Opening("We do not use", MentionStrength.EXCLUDED),
    Opening("Diferenciais:", MentionStrength.OPTIONAL),
    Opening("Requisitos obrigatórios:", MentionStrength.REQUIRED),
    Opening("Dispensa experiência com", MentionStrength.NOT_REQUIRED),
    Opening("Não utilizamos", MentionStrength.EXCLUDED),
)
CLOSINGS = (
    Closing("", None),
    Closing("are required", MentionStrength.REQUIRED),
    Closing("is required", MentionStrength.REQUIRED, plural=False),
    Closing("are not required", MentionStrength.NOT_REQUIRED),
    Closing("is a plus", MentionStrength.OPTIONAL, plural=False),
    Closing("são obrigatórios", MentionStrength.REQUIRED),
    Closing("é obrigatório", MentionStrength.REQUIRED, plural=False),
    Closing("é desejável", MentionStrength.OPTIONAL, plural=False),
    Closing("required", MentionStrength.REQUIRED, after_comma=True),
    Closing("obrigatório", MentionStrength.REQUIRED, after_comma=True),
    Closing("a plus", MentionStrength.OPTIONAL, after_comma=True),
    Closing("not required", MentionStrength.NOT_REQUIRED, after_comma=True),
)
SEPARATORS = (", ", " and ", " or ", " e ", " ou ", " / ", ", and ", ", or ")
WORDS = ("alpha", "beta", "gamma", "delta", "omega", "sigma", "kappa", "zeta")


@dataclass(frozen=True)
class Case:
    opening: Opening
    closing: Closing
    before: tuple[str, ...]
    after: tuple[str, ...]
    separators: tuple[str, ...]

    def text(self) -> str:
        sequence = (*self.before, "Python", *self.after)
        body = sequence[0] + "".join(
            separator + item for separator, item in zip(self.separators, sequence[1:], strict=True)
        )
        text = f"{self.opening.text} {body}" if self.opening.text else body
        if not self.closing.text:
            return text
        joiner = ", " if self.closing.after_comma else " "
        return f"{text}{joiner}{self.closing.text}"

    def expected(self, *, structured: bool) -> MentionStrength:
        closing = self.closing.strength
        ambiguous = self.closing.after_comma and closing is MentionStrength.REQUIRED
        if ambiguous:
            closing = None
        if self.opening.encloses_required and (ambiguous or closing is MentionStrength.REQUIRED):
            closing, ambiguous = None, False
        local: set[MentionStrength] = set()
        inherited: set[MentionStrength] = set()
        if self.opening.strength is not None:
            (inherited if self.before else local).add(self.opening.strength)
        crossed = [
            word
            for separator in self.separators[len(self.before) :]
            if (word := separator.strip(" ,"))
        ]
        disjunctive = bool(crossed) and all(word in DISJUNCTIVE for word in crossed)
        if closing is not None:
            if not self.after:
                local.add(closing)
            elif self.closing.plural or disjunctive:
                inherited.add(closing)
        qualifiers = local or inherited
        if not qualifiers and ambiguous:
            return MentionStrength.AMBIGUOUS
        default = MentionStrength.REQUIRED if structured else MentionStrength.MENTIONED
        return next((item for item in PRECEDENCE if item in qualifiers), default)


def plain_items(count: int, prefix: str) -> tuple[str, ...]:
    return tuple(f"{prefix}{index}" for index in range(count))


def random_case(rng: random.Random, max_items: int) -> Case:
    def item() -> str:
        return " ".join(
            f"{rng.choice(WORDS)}{rng.randrange(100)}" for _ in range(rng.choice((1, 1, 1, 2, 3)))
        )

    before = tuple(item() for _ in range(rng.randrange(max_items + 1)))
    after = tuple(item() for _ in range(rng.randrange(max_items + 1)))
    separators = tuple(rng.choice(SEPARATORS) for _ in range(len(before) + len(after)))
    return Case(rng.choice(OPENINGS), rng.choice(CLOSINGS), before, after, separators)

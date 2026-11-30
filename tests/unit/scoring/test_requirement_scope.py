"""Requirement scope of qualifiers, lists and structured headings (fictitious data)."""

import time
from datetime import datetime

import pytest

from job_hunter.application.mock_pipeline import MockPipelineResult
from job_hunter.config.models import BusinessRules
from job_hunter.domain.models import CandidateProfileVersion, JobPosting
from job_hunter.scoring.job_requirements import (
    MentionStrength,
    has_job_fundamental,
    mention_strengths,
    requests_advanced_english,
    technology_evidence,
    term_pattern,
)
from job_hunter.scoring.scorer import DeterministicScorer


@pytest.fixture
def vacancy(pipeline_result: MockPipelineResult) -> JobPosting:
    source = next(job for job in pipeline_result.jobs if job.group_key == "mock-aurora-go-backend")
    return source.model_copy(
        update={
            "title": "Backend Engineer",
            "description": "Fictitious vacancy.",
            "requirements": [],
            "technologies": [],
            "primary_technology": None,
        }
    )


def _evidence(
    job: JobPosting, rules: BusinessRules, *, description: str = "", requirements: list[str]
) -> tuple[set[str], set[str], set[str]]:
    updated = job.model_copy(
        update={"description": description or job.description, "requirements": requirements}
    )
    evidence = technology_evidence(
        updated, rules.scoring.technology, rules.scoring.case_sensitive_exclusions
    )
    return set(evidence.required), set(evidence.stack_hints), set(evidence.mentioned)


@pytest.mark.parametrize(
    ("description", "requirements", "required", "hints", "mentioned"),
    [
        ("", ["Nice to have: Kotlin, Scala"], set(), set(), {"kotlin", "scala"}),
        ("Nice to have: Python, Java and Go.", [], set(), set(), {"python", "java", "go"}),
        (
            "Python, Java and Go are required.",
            [],
            {"python", "java", "go"},
            {"python", "java", "go"},
            {"python", "java", "go"},
        ),
        ("", ["Kotlin or Ruby is a plus"], set(), set(), {"kotlin", "ruby"}),
        ("Kotlin, Scala or Ruby is a plus.", [], set(), set(), {"kotlin", "scala", "ruby"}),
        ("Kotlin ou Scala é desejável.", [], set(), set(), {"kotlin", "scala"}),
        ("No Java or Python experience is required.", [], set(), set(), set()),
        ("", ["No Java or Python experience is required."], set(), set(), set()),
        ("No experience with Java or Python is required.", [], set(), set(), set()),
        ("Java e Kotlin não são obrigatórios.", [], set(), set(), set()),
        ("Java is not required, Python is mandatory.", [], {"python"}, {"python"}, {"python"}),
        (
            "We use Java, and Python is required.",
            [],
            {"python"},
            {"java", "python"},
            {"java", "python"},
        ),
        (
            "Not looking for Java developers; Python required",
            [],
            {"python"},
            {"python"},
            {"python"},
        ),
        ("", ["Nice to have:", "Kotlin"], set(), set(), {"kotlin"}),
        (
            "",
            ["Nice to have:", "Kotlin", "Requirements:", "Python"],
            {"python"},
            {"python"},
            {"kotlin", "python"},
        ),
        (
            "",
            ["Nice to have:", "Kotlin", "Responsibilities:", "Python"],
            {"python"},
            {"python"},
            {"kotlin", "python"},
        ),
        ("", ["Nice to have:", "Python is required"], {"python"}, {"python"}, {"python"}),
        ("Nice to have:\nKotlin", [], set(), {"kotlin"}, {"kotlin"}),
        (
            "Requirements: Python. We also use Kotlin.",
            [],
            {"python"},
            {"python", "kotlin"},
            {"python", "kotlin"},
        ),
        ("Required: Java", [], {"java"}, {"java"}, {"java"}),
        ("Requisitos obrigatórios: Python, Django", [], {"python"}, {"python"}, {"python"}),
        ("Python is a must", [], {"python"}, {"python"}, {"python"}),
        ("Nice to have: Java, Python is required", [], {"python"}, {"python"}, {"java", "python"}),
        ("Diferencial: Java, Python é obrigatório", [], {"python"}, {"python"}, {"java", "python"}),
        ("No Java experience required, Python required", [], {"python"}, {"python"}, {"python"}),
        ("We do not use Java, Python required", [], {"python"}, {"python"}, {"python"}),
        ("Não utilizamos Java, Python obrigatório", [], {"python"}, {"python"}, {"python"}),
        (
            "Nice to have: Java, Python is required, Go",
            [],
            {"python"},
            {"python", "go"},
            {"java", "python", "go"},
        ),
        (
            "",
            ["Nice to have:", "Kotlin", "Responsibilities", "Python"],
            {"python"},
            {"python"},
            {"kotlin", "python"},
        ),
        (
            "",
            ["Diferenciais", "Kotlin", "Responsabilidades", "Python"],
            {"python"},
            {"python"},
            {"kotlin", "python"},
        ),
    ],
)
def test_qualifiers_reach_the_whole_list_but_not_other_clauses_or_sections(
    vacancy: JobPosting,
    rules: BusinessRules,
    description: str,
    requirements: list[str],
    required: set[str],
    hints: set[str],
    mentioned: set[str],
) -> None:
    assert _evidence(vacancy, rules, description=description, requirements=requirements) == (
        required,
        hints,
        mentioned,
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Experience with Java is not required.", MentionStrength.NOT_REQUIRED),
        ("Não é necessário conhecer Java.", MentionStrength.NOT_REQUIRED),
        ("Dispensa experiência com Java.", MentionStrength.NOT_REQUIRED),
        ("Not looking for Java developers.", MentionStrength.EXCLUDED),
        ("We do not use Java.", MentionStrength.EXCLUDED),
        ("Não utilizamos Java.", MentionStrength.EXCLUDED),
        ("This is not a Java role.", MentionStrength.EXCLUDED),
    ],
)
def test_absent_obligation_is_distinct_from_explicit_prohibition(
    text: str, expected: MentionStrength
) -> None:
    assert list(mention_strengths([text], term_pattern(["java"]), structured=False)) == [expected]


def _items(count: int) -> str:
    return ", ".join(f"tool{index}" for index in range(count))


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (f"Nice to have: {_items(11)}, Python", MentionStrength.OPTIONAL),
        (f"Nice to have: {_items(12)}, Python", MentionStrength.OPTIONAL),
        (f"Requirements: {_items(11)}, Python", MentionStrength.REQUIRED),
        (f"Requirements: {_items(12)}, Python", MentionStrength.REQUIRED),
        (f"No experience with {_items(11)} or Python is required.", MentionStrength.NOT_REQUIRED),
        (f"We do not use {_items(11)} or Python", MentionStrength.EXCLUDED),
        (f"Python, {_items(11)} are not required", MentionStrength.NOT_REQUIRED),
        (f"{_items(11)}, Python", MentionStrength.REQUIRED),
        (f"{_items(12)}, Python", MentionStrength.UNDETERMINED),
        # Contiguous plain parts are counted on both sides of the occurrence.
        (f"{_items(6)}, Python, {_items(5)}", MentionStrength.REQUIRED),
        (f"{_items(6)}, Python, {_items(6)}", MentionStrength.UNDETERMINED),
        (f"{_items(12)}, Python, tool99", MentionStrength.UNDETERMINED),
        # Under overflow only a local qualifier counts; inherited ones may be incomplete.
        (f"Nice to have: {_items(7)}, Python, {_items(6)}", MentionStrength.UNDETERMINED),
        (f"Requirements: {_items(7)}, Python, {_items(6)}", MentionStrength.UNDETERMINED),
        (f"No experience with {_items(7)}, Python, {_items(6)}", MentionStrength.UNDETERMINED),
        (f"We do not use {_items(7)}, Python, {_items(6)}", MentionStrength.UNDETERMINED),
        # 5 plain parts before (the first item shares the qualifier part) and 6 after.
        (f"Nice to have: {_items(6)}, Python, {_items(6)}", MentionStrength.OPTIONAL),
        (f"Requirements: {_items(6)}, Python, {_items(6)}", MentionStrength.REQUIRED),
        (f"Nice to have: Python, {_items(12)}", MentionStrength.OPTIONAL),
        (f"We do not use Python, {_items(12)}", MentionStrength.EXCLUDED),
        # Under overflow a closing "required" may belong to an unseen negation.
        (f"Nice to have: {_items(13)}, Python is required", MentionStrength.UNDETERMINED),
        (f"No experience with {_items(12)} or Python is required.", MentionStrength.NOT_REQUIRED),
        (f"We do not use {_items(12)} or Python", MentionStrength.EXCLUDED),
        (f"Python, {_items(12)} are not required", MentionStrength.NOT_REQUIRED),
        (f"Nice to have: {_items(13)}, Python", MentionStrength.UNDETERMINED),
        (f"Nice to have: {_items(30)}, Python", MentionStrength.UNDETERMINED),
        (f"No experience with {_items(13)} or Python is required.", MentionStrength.UNDETERMINED),
        (f"We do not use {_items(13)} or Python", MentionStrength.UNDETERMINED),
        (f"Requirements: {_items(13)}, Python", MentionStrength.UNDETERMINED),
        (f"Python, {_items(13)} are not required", MentionStrength.UNDETERMINED),
        (
            "Nice to have: "
            + ", ".join(f"averyveryverylongtoolname{index}" for index in range(30))
            + ", Python",
            MentionStrength.UNDETERMINED,
        ),
    ],
)
def test_list_reach_boundary_is_eleven_twelve_inherited_and_thirteen_undetermined(
    text: str, expected: MentionStrength
) -> None:
    assert list(mention_strengths([text], term_pattern(["python"]), structured=True)) == [expected]


@pytest.mark.parametrize(
    ("description", "requirements", "expected"),
    [
        ("Nice to have: Kotlin, advanced English.", [], False),
        ("", ["Nice to have:", "Advanced English"], False),
        ("Fluent English is not required.", [], False),
        ("Advanced English required.", [], True),
        ("", ["Requirements:", "Advanced English"], True),
    ],
)
def test_english_requirement_uses_the_same_scope(
    vacancy: JobPosting,
    rules: BusinessRules,
    description: str,
    requirements: list[str],
    expected: bool,
) -> None:
    job = vacancy.model_copy(
        update={"description": description or vacancy.description, "requirements": requirements}
    )

    assert (
        requests_advanced_english(job, rules.scoring.risk_rules.mandatory_english_terms) is expected
    )


@pytest.mark.parametrize(
    ("description", "requirements", "expected"),
    [
        ("Nice to have: Kotlin, AWS.", [], False),
        ("", ["Nice to have:", "AWS"], False),
        ("AWS and Kotlin are not required.", [], False),
        ("AWS is required.", [], True),
        ("", ["AWS"], True),
    ],
)
def test_fundamentals_use_the_same_scope(
    vacancy: JobPosting,
    rules: BusinessRules,
    description: str,
    requirements: list[str],
    expected: bool,
) -> None:
    cloud = next(signal for signal in rules.scoring.fundamental_signals if signal.id == "cloud")
    job = vacancy.model_copy(
        update={"description": description or vacancy.description, "requirements": requirements}
    )

    assert has_job_fundamental(cloud, job, rules.scoring.case_sensitive_exclusions) is expected


def test_optional_english_in_a_list_keeps_the_baseline_priority(
    vacancy: JobPosting,
    candidate: CandidateProfileVersion,
    rules: BusinessRules,
    reference_time: datetime,
) -> None:
    scorer = DeterministicScorer()
    baseline_job = vacancy.model_copy(
        update={"description": "Build REST APIs and distributed systems with Python."}
    )
    optional_job = baseline_job.model_copy(
        update={
            "description": f"{baseline_job.description} Nice to have: Kotlin, advanced English.",
            "requirements": [
                "Nice to have: Kotlin, Scala",
                "No Ruby or PHP experience is required.",
            ],
        }
    )

    baseline = scorer.score(baseline_job, candidate, rules, evaluated_at=reference_time)
    evaluation = scorer.score(optional_job, candidate, rules, evaluated_at=reference_time)

    assert evaluation.priority_score == baseline.priority_score
    assert evaluation.recommendation is baseline.recommendation
    assert not evaluation.human_review_required
    assert not any("required technology" in gap for gap in evaluation.technical_gaps)
    assert not evaluation.recommended_despite_stack_difference


@pytest.mark.parametrize(
    "clause",
    [
        "python and " * 800 + "x",
        "nice to have: " + "kotlin, " * 2000 + "python",
        "no " + "java or " * 1500 + "python skills",
    ],
)
def test_long_clauses_without_punctuation_stay_fast(clause: str) -> None:
    started = time.perf_counter()
    list(mention_strengths([clause], term_pattern(["python", "kotlin"]), structured=True))

    assert time.perf_counter() - started < 2


@pytest.mark.parametrize("term", ["Python", "AWS", "advanced English"])
def test_distributed_plain_lists_are_undetermined_for_every_consumer(
    vacancy: JobPosting, rules: BusinessRules, term: str
) -> None:
    exclusions = rules.scoring.case_sensitive_exclusions
    english = rules.scoring.risk_rules.mandatory_english_terms
    cloud = next(signal for signal in rules.scoring.fundamental_signals if signal.id == "cloud")

    def counts(job: JobPosting) -> bool:
        if term == "Python":
            return (
                "python" in technology_evidence(job, rules.scoring.technology, exclusions).required
            )
        if term == "AWS":
            return has_job_fundamental(cloud, job, exclusions)
        return requests_advanced_english(job, english)

    within = vacancy.model_copy(update={"requirements": [f"{_items(6)}, {term}, {_items(5)}"]})
    beyond = vacancy.model_copy(update={"requirements": [f"{_items(6)}, {term}, {_items(6)}"]})

    assert counts(within)
    assert not counts(beyond)

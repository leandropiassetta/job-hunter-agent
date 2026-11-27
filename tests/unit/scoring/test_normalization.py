"""Precise term matching for ambiguous technology names."""

from job_hunter.scoring.normalization import canonical_technology, contains_exact_term


def test_exact_term_requires_case_and_word_boundaries() -> None:
    assert contains_exact_term("Experience with Go and Kafka", "Go")
    assert contains_exact_term("Stack: Go/PostgreSQL", "Go")
    assert not contains_exact_term("We go to market fast", "Go")
    assert not contains_exact_term("Google, MongoDB and Django", "Go")


def test_exact_term_ignores_excluded_phrases_case_insensitively() -> None:
    exclusions = ["go-to-market", "go-live"]

    assert not contains_exact_term("Join our Go-To-Market squad", "Go", excluded_phrases=exclusions)
    assert contains_exact_term("Go services before the go-live", "Go", excluded_phrases=exclusions)


def test_case_sensitive_aliases_canonicalize_structured_values() -> None:
    aliases = {"go": ["golang"], "java": ["java", "spring boot"]}
    case_sensitive = {"go": ["Go"], "java": ["Spring"]}

    assert canonical_technology("Go", aliases, case_sensitive) == "go"
    assert canonical_technology("Golang", aliases, case_sensitive) == "go"
    assert canonical_technology("Spring", aliases, case_sensitive) == "java"
    assert canonical_technology("Kafka", aliases, case_sensitive) == "kafka"

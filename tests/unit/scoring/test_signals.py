"""Configurable role and fundamental signal matching."""

from job_hunter.config.models import SignalRule
from job_hunter.scoring.signals import signal_matches


def test_title_only_signal_ignores_description() -> None:
    signal = SignalRule(id="developer-title", terms=["developer"], points=30, title_only=True)

    assert signal_matches(signal, title="Python Developer", text="Python Developer. Build APIs.")
    assert not signal_matches(
        signal, title="Account Executive", text="Account Executive. Support each developer."
    )


def test_excluded_terms_block_a_signal() -> None:
    signal = SignalRule(
        id="developer-title",
        terms=["developer"],
        points=30,
        title_only=True,
        excluded_terms=["business developer"],
    )

    assert not signal_matches(signal, title="Business Developer", text="Business Developer")


def test_case_sensitive_terms_use_original_text() -> None:
    signal = SignalRule(id="apis", terms=["restful"], points=15, case_sensitive_terms=["REST"])

    assert signal_matches(signal, title="", text="Design REST endpoints")
    assert not signal_matches(signal, title="", text="Help the rest of the team")

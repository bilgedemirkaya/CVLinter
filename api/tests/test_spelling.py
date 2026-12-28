"""Spelling: real typos get flagged, engineers' vocabulary does not.

Every "passes" case here was a false alarm on the real-CV corpus while the
check was being built.
"""

import pytest

from app.checks.content import known_words, lint_line
from app.checks.report import deterministic_findings
from app.checks.score import compute_score
from app.checks.spelling import misspellings
from app.parsing.mapper import map_resume
from tests.test_content_lint import _doc


@pytest.mark.parametrize(
    ("text", "word", "suggestion"),
    [
        # all three were in real CVs in the corpus
        ("Computer Sofware Engineering", "Sofware", "software"),
        ("Deveopment of Docker images", "Deveopment", "development"),
        ("Built a screening tool usin ML", "usin", "using"),
    ],
)
def test_a_real_typo_is_flagged_with_its_spelling(text, word, suggestion):
    assert misspellings(text) == [(word, suggestion)]


@pytest.mark.parametrize(
    "text",
    [
        # British spellings: correct, just not American
        "Analysed behaviour and optimised synchronisation for the programme",
        # engineers' words a general dictionary doesn't hold
        "Owned the frontend, backend and auth for the admin dashboard",
        # names: one letter from a rarer word ("denim") is not a typo
        "Supervised by Prof. Deniz Can",
        # contractions split at the apostrophe ("didn", "doesn")
        "It didn't scale and doesn\u2019t today",
        # a word a PDF broke across lines
        "Filtering, sorting, com\u2011 menting and competi\u2011 tions",
        # links and file names
        "github.com/someone/visprobe and config.yamll",
        # ML words flagged on real CVs (2026-12-27): "recommended", "evil"
        "Built a recommender system and its eval harness",
    ],
)
def test_vocabulary_that_was_a_false_alarm_passes(text):
    assert misspellings(text) == []


def test_a_listed_skill_is_not_a_typo():
    """A word the CV lists as a skill is vouched for, however odd it looks."""
    assert misspellings("Built premoves handling", frozenset({"premoves"})) == []


def _scored(bullets):
    """The report the way /parse builds it: both lanes, then the score."""
    doc = _doc(bullets)
    parsed = map_resume(doc)
    parsed.findings = deterministic_findings(doc, parsed)
    parsed.score = compute_score(parsed)
    return parsed


def test_report_gives_one_finding_per_word_and_never_moves_the_score():
    with_typo = _scored(
        [
            "Sofware pipeline for payments, rebuilt twice",
            "Moved the Sofware team onto typed queues in 2022",
        ]
    )
    clean = _scored(
        [
            "Software pipeline for payments, rebuilt twice",
            "Moved the Software team onto typed queues in 2022",
        ]
    )
    typos = [f for f in with_typo.findings if f.rule == "typo"]

    assert len(typos) == 1
    assert typos[0].lane == "content"
    assert typos[0].detected_value == "Sofware"
    assert '"software"' in typos[0].message
    assert not [f for f in clean.findings if f.rule == "typo"]
    # content findings never touch the parse score
    assert with_typo.score == clean.score


def test_the_inline_recheck_flags_and_clears_a_typo():
    """Fixing the word in the editor clears it, the same rule both places."""

    def rules(text: str) -> list[str]:
        return [h.rule for h in lint_line(text, "bullet", frozenset()).hits]

    assert rules("Built the Sofware pipeline for card payments") == ["typo"]
    assert rules("Built the Software pipeline for card payments") == []


def test_the_inline_recheck_trusts_the_cvs_own_skills():
    """Misfire: a listed skill was called a typo on re-check ("Scala" as
    "scale"), which the report never said."""
    line = "Built the Scala pipeline for card payments"
    assert [h.rule for h in lint_line(line, "bullet", frozenset()).hits] == ["typo"]
    assert lint_line(line, "bullet", known_words(["Scala", "Go"])).hits == []

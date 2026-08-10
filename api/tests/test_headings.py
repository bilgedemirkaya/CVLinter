"""Finding section headings in the extracted text.

Affinda hands back one long line with the source layout's breaks collapsed,
so "the heading is on its own line" isn't available: shape has to decide.
Regression guard for the 2026-08-10 misfire, where a CV whose headings were
Title Case ("Skills", "Experiences") exported with no skills section at all,
because matching was ALL CAPS only.
"""

from app.models import SECTION_HEADING_MARKERS, heading_spans
from app.services.content_lint import skills_section_text


def _slice(raw_text: str) -> str | None:
    return skills_section_text({"data": {"rawText": raw_text}})


SKILLS = SECTION_HEADING_MARKERS["skills"]


def test_title_case_heading_is_a_heading():
    """The misfire: this is the shape of a real CV's extraction."""
    raw = (
        "Hacettepe University - International Relations September 2019 "
        "Skills Languages: JavaScript, TypeScript, Python, PHP"
    )
    assert _slice(raw) == "Skills Languages: JavaScript, TypeScript, Python, PHP"


def test_all_caps_heading_still_works():
    raw = "EXPERIENCE Chess.com SKILLS Languages: TypeScript, Python"
    assert _slice(raw) == "SKILLS Languages: TypeScript, Python"


def test_a_company_name_is_not_a_heading():
    """ "Technologies" is a marker word and also half the company names in
    tech. What follows tells them apart: a heading is never followed by a
    lowercase word, a comma, or a period."""
    assert _slice("Software Specialist @ TAV Technologies in Istanbul") is None
    assert _slice("Engineer, Acme Technologies, Krakow. Built pipelines") is None
    assert _slice("Consulted at Acme Technologies. Built data pipelines") is None


def test_prose_is_not_a_heading():
    assert _slice("Strong communication skills and 5 years of experience") is None
    assert _slice("Deep technical skills across the stack") is None


def test_a_category_label_does_not_end_the_section():
    """ "Languages:" inside a skills block is a label, not the start of a
    languages section. Without the colon rule the slice would be cut to
    almost nothing."""
    raw = "Skills Languages: Go, Python Frameworks: Django, FastAPI"
    assert _slice(raw) == raw


def test_the_next_section_ends_it_even_in_the_plural():
    raw = "Skills Languages: Go, Python Experiences Senior Engineer, Acme"
    assert _slice(raw) == "Skills Languages: Go, Python "


def test_spans_come_back_in_document_order():
    raw = "SKILLS Languages: Go Tech Stack Docker"
    spans = heading_spans(raw, SKILLS)
    assert [raw[s:e] for s, e in spans] == ["SKILLS", "Tech Stack"]


def test_no_heading_means_no_section():
    assert heading_spans("Jordan Reyes jordan@example.com Berlin", SKILLS) == []
    assert _slice("") is None

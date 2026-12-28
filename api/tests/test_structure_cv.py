"""Our own reader's code checks (parsing/structure.py): offline, no model call."""

import asyncio

from app.parsing.extract import Extracted
from app.parsing.mapper import map_resume
from app.parsing.structure import (
    CVEducation,
    CVJob,
    CVStructure,
    build_document,
    total_years,
)

TEXT = """Jane Doe
London, UK  jane@example.com  +44 7700 900123  github.com/janedoe
EXPERIENCE
Backend Engineer, Acme  Jan 2021 – Present
Full Time
• Cut checkout latency 40% by moving the developer\u2019s cron job \u2192 a queue
• Built payment APIs in Python
EDUCATION
BSc Computer Science, University of Leeds 2016 – 2019
SKILLS
Python, Go, PostgreSQL
"""


def _cv(**changes):
    base = {
        "name": "Jane Doe",
        "location": "London, UK",
        "city": "London",
        "country_code": "UK",
        "summary": "",
        "jobs": [
            CVJob(
                title="Backend Engineer",
                employer="Acme",
                start="2021-01",
                end="Present",
                bullets=[
                    "Cut checkout latency 40% by moving the developer's cron job a queue",
                    "Built payment APIs in Python and Rust",  # not in the CV
                ],
            )
        ],
        "education": [
            CVEducation(
                line="BSc Computer Science, University of Leeds",
                institution="University of Leeds",
                degree="BSc",
                field="Computer Science",
                start="2016",
                end="2019",
            )
        ],
        "projects": [],
        "skills": ["Python", "Go", "Java"],  # Java isn't listed
        "tools_mentioned": [],
    }
    return CVStructure(**(base | changes))


def _parsed(cv=None):
    extracted = Extracted(text=TEXT, page_widths=[595.0], scanned=False)
    return map_resume(build_document(extracted, cv or _cv()))


def test_only_words_in_the_cv_survive():
    """The model sorts; it never adds. An invented bullet or skill is
    dropped, while curly quotes and arrow glyphs don't count as different
    words (both seen in real PDFs, 2026-12-27)."""
    parsed = _parsed()
    assert parsed.work_experience[0].bullets == [
        "Cut checkout latency 40% by moving the developer's cron job a queue"
    ]
    assert parsed.skills_flat == ["Python", "Go"]


def test_whole_words_only():
    parsed = _parsed(_cv(skills=["Pytho", "Go"]))
    assert parsed.skills_flat == ["Go"]


def test_contact_comes_from_patterns_in_code():
    parsed = _parsed()
    assert parsed.contact.email == "jane@example.com"
    assert parsed.contact.phone == "+44 7700 900123"
    assert parsed.contact.name == "Jane Doe"


def test_a_date_range_is_not_a_phone_number():
    extracted = Extracted(text="Jane Doe 2019 - 2021", page_widths=[], scanned=False)
    doc = build_document(extracted, _cv(jobs=[], education=[]))
    assert doc["data"]["phoneNumber"] == []


def test_country_names_become_iso_codes():
    assert _parsed().pay_inputs.country_code == "GB"


def test_a_contract_type_is_not_a_job_title():
    job = _cv().jobs[0].model_copy(update={"title": "Full Time"})
    assert _parsed(_cv(jobs=[job])).work_experience[0].title is None


def test_dates_need_their_year_in_the_cv():
    job = _cv().jobs[0].model_copy(update={"start": "2018-01"})
    parsed = _parsed(_cv(jobs=[job]))
    assert parsed.work_experience[0].start_date is None
    assert parsed.work_experience[0].end_date == "Present"


def test_overlapping_jobs_count_once():
    jan_2020, dec_2020 = 2020 * 12 + 1, 2020 * 12 + 12
    assert total_years([(jan_2020, dec_2020), (jan_2020 + 6, dec_2020)]) == 1.0
    assert total_years([]) is None


def test_the_reader_counts_toward_the_daily_ai_spend(monkeypatch):
    """Counted, never paused: an upload always gets a report."""
    from types import SimpleNamespace

    import anthropic

    from app import spend
    from app.parsing import structure

    response = SimpleNamespace(
        parsed_output=_cv(),
        stop_reason="end_turn",
        usage=SimpleNamespace(input_tokens=0, output_tokens=2_000_000),
    )

    async def parse(**kw):
        return response

    client = SimpleNamespace(messages=SimpleNamespace(parse=parse))
    monkeypatch.setattr(anthropic, "AsyncAnthropic", lambda **kw: client)
    monkeypatch.setattr(spend, "DAILY_LIMIT_USD", 0.5)

    assert asyncio.run(structure.classify(TEXT)).name == "Jane Doe"
    assert spend.spent_today() == 1.0
    assert not spend.ai_budget_left()

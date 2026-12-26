"""Job post matching: four groups, each one backed by the candidate's own
lines, enforced in code whatever the model claims. Offline: the model call
is replaced by canned answers."""

import logging

import pytest

from app.models import ParseResponse
from app.services import jd_match
from app.services.jd_match import (
    AskClassification,
    MatchClassifications,
    build_cv_lines,
)

JOB_POST = "Backend engineer. " + "We build payment APIs in Python on AWS. " * 5


def _cv() -> ParseResponse:
    return ParseResponse(
        contact={"name": "Jane Doe", "email": "jane@example.com"},
        summary="Backend engineer.",
        work_experience=[
            {
                "employer": "Acme",
                "title": "Engineer",
                "bullets": [
                    "Built payment APIs in Python serving 2M requests a day",
                    "Ran the services on Google Cloud with Terraform",
                ],
            }
        ],
        # what the parser calls the skills is not what the candidate wrote
        skills_flat=["Python (Programming Language)", "Apache Kafka", "Water Supply"],
        raw={"data": {"rawText": "SKILLS\nPython, Kafka\nEDUCATION\nMIT"}},
    )


def _ask(status, indices, *, ask="x", similar="", required=True, next_step=""):
    return AskClassification(
        ask=ask,
        required=required,
        status=status,
        line_indices=indices,
        similar=similar,
        note="n",
        next_step=next_step,
    )


@pytest.fixture
def lines():
    # 0 summary, 1-2 work at Acme, 3 Python skill, 4 Kafka skill
    return build_cv_lines(_cv())


def _resolve(asks, lines):
    return jd_match._resolve(MatchClassifications(asks=asks), lines)


def test_have_needs_a_work_line(lines):
    rows = _resolve(
        [
            _ask("have", [1], ask="Python APIs"),
            _ask("have", [4], ask="Kafka"),  # skills list only: not proof
        ],
        lines,
    ).asks
    assert [(r.ask, r.status) for r in rows] == [
        ("Python APIs", "have"),
        ("Kafka", "listed"),
    ]
    assert [line.where for line in rows[0].lines] == ["Acme"]
    assert [line.where for line in rows[1].lines] == ["skills"]


def test_close_needs_a_work_line_and_names_only_what_it_says(lines):
    rows = _resolve(
        [
            _ask("close", [2], ask="AWS", similar="Google Cloud"),
            # the named thing isn't in the line: still close, name not shown
            _ask("close", [2], ask="Azure", similar="DigitalOcean"),
            # a close match backed only by the skills list isn't one
            _ask("close", [4], ask="RabbitMQ", similar="Kafka"),
        ],
        lines,
    ).asks
    assert [(r.status, r.similar) for r in rows] == [
        ("close", "Google Cloud"),
        ("close", None),
        ("listed", None),
    ]
    assert [line.where for line in rows[1].lines] == ["Acme"]


def test_skills_are_quoted_as_the_candidate_wrote_them(lines):
    """Not the parser's names ("Python (Programming Language)"), and never
    a skill it inferred from prose ("Water Supply")."""
    assert [line.text for line in lines if line.kind == "skill"] == ["Python", "Kafka"]


def test_a_downgraded_row_does_not_keep_the_failed_claim(lines):
    """Live misfire 2026-12-24: a row the code moved to "Not in your CV"
    still said the work showed "payments domain familiarity"."""
    claim = _ask("close", [4], ask="Payments")  # cites only a skill
    claim.note = "Work shows payments domain familiarity."
    row = _resolve([claim], lines).asks[0]
    assert row.status == "listed"
    assert row.note == "Named in your skills or summary, but no work line shows it."


def test_made_up_line_numbers_are_dropped(lines):
    row = _resolve([_ask("have", [99])], lines).asks[0]
    assert row.status == "missing"
    assert row.lines == []


def test_required_asks_come_first_and_counts_add_up(lines):
    result = _resolve(
        [
            _ask("missing", [], ask="Go", required=False),
            _ask("have", [1], ask="Python"),
            _ask("have", [1], ask="python"),  # duplicate, merged
            _ask("listed", [4], ask="Kafka"),
        ],
        lines,
    )
    assert [r.ask for r in result.asks] == ["Python", "Kafka", "Go"]
    assert (result.have, result.listed, result.close, result.missing) == (1, 1, 0, 1)


def test_the_output_has_no_field_for_wording_or_keywords():
    """Authenticity by construction: the model can sort, cite, and say what
    to go and do. A rewrite has nowhere to travel: no field holds CV text."""
    assert set(AskClassification.model_fields) == {
        "ask",
        "required",
        "status",
        "line_indices",
        "similar",
        "note",
        "next_step",
    }


def test_next_steps_are_for_gaps_only(lines):
    rows = _resolve(
        [
            _ask("have", [1], ask="Python APIs", next_step="Keep going"),
            _ask("missing", [], ask="Rust", next_step="Build a small CLI tool in Rust"),
        ],
        lines,
    ).asks
    assert rows[0].next_step is None
    assert rows[1].next_step == "Build a small CLI tool in Rust"


def test_a_moved_ask_gets_a_step_for_its_new_group(lines):
    """The model's step was written for the group it claimed. When the code
    moves the ask, that advice no longer fits, so a plain one replaces it."""
    rows = _resolve(
        [_ask("have", [4], ask="Kafka", next_step="")],  # skills only -> listed
        lines,
    ).asks
    assert rows[0].status == "listed"
    assert rows[0].next_step == jd_match._DEFAULT_NEXT_STEPS["listed"]


def test_next_step_never_carries_an_em_dash(lines):
    rows = _resolve(
        [_ask("missing", [], ask="Go", next_step="Try Go \u2014 build a small API")],
        lines,
    ).asks
    assert "\u2014" not in rows[0].next_step


def test_match_endpoint(client, monkeypatch, caplog):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setenv("DISK_CACHE", "")
    monkeypatch.setattr(
        jd_match,
        "_classify",
        lambda jd, lines, timeline: MatchClassifications(
            asks=[
                _ask("have", [1], ask="Python APIs"),
                _ask("close", [2], ask="AWS", similar="Google Cloud"),
                _ask("missing", [], ask="Go"),
            ]
        ),
    )
    body = {"jd_text": JOB_POST, "result": _cv().model_dump()}
    with caplog.at_level(logging.INFO, logger="cvlinter.telemetry"):
        r = client.post("/match", json=body)

    assert r.status_code == 200
    data = r.json()
    assert [a["status"] for a in data["asks"]] == ["have", "close", "missing"]
    # telemetry: counts only, nothing from the post or the CV
    assert "match_metrics asks=3 have=1 listed=0 close=1 missing=1" in caplog.text
    for content in ("Acme", "Google Cloud", "payment"):
        assert content not in caplog.text


def test_match_endpoint_rejects_a_too_short_post(client, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    r = client.post("/match", json={"jd_text": "Python", "result": _cv().model_dump()})
    assert r.status_code == 400


def test_match_endpoint_without_a_key_says_so_plainly(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    r = client.post("/match", json={"jd_text": JOB_POST, "result": _cv().model_dump()})
    assert r.status_code == 503
    assert r.json()["detail"] == "Job matching isn't available right now."


def test_a_next_step_about_writing_the_cv_is_replaced(lines):
    """Seen live: "Add dates and total years to CV summary". A next step is
    something to do, never something to write."""
    rows = _resolve(
        [
            _ask(
                "missing",
                [],
                ask="5+ years backend",
                next_step="Add dates and total years of experience to CV summary.",
            )
        ],
        lines,
    ).asks
    assert rows[0].next_step == jd_match._DEFAULT_NEXT_STEPS["missing"]


def test_the_model_sees_each_jobs_dates():
    """Without dates, "5+ years" asks always came back missing."""
    cv = _cv()
    cv.work_experience[0].start_date = "2019-06"
    cv.work_experience[0].end_date = "Present"
    cv.pay_inputs.years_experience = 7.5

    timeline = jd_match.cv_timeline(cv)

    assert timeline["total_years"] == 7.5
    assert timeline["jobs"] == [
        {"where": "Acme", "title": "Engineer", "dates": "2019-06 to Present"}
    ]

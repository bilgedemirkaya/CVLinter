"""Job post matching: four groups, each one backed by the candidate's own
lines, enforced in code whatever the model claims. Offline: the model call
is replaced by canned answers."""

import logging

import pytest
from conftest import as_async

from app.match import cv_lines, jd_match, models, readiness
from app.match import facts as match_facts
from app.match.cv_lines import build_cv_lines
from app.match.models import (
    AskClassification,
    FieldChange,
    JobPlace,
    MatchClassifications,
    PostedPay,
)
from app.models import ParseResponse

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


NO_PAY = PostedPay(stated=False, low=0, high=0, currency="", period="year")
NO_PLACE = JobPlace(country_code="", city="", years_asked=None, level="", title="")
SAME_FIELD = FieldChange(is_change=False, from_field="", to_field="")


def _classes(asks, **fields):
    return MatchClassifications(
        **{
            "asks": asks,
            "posted_pay": NO_PAY,
            "place": NO_PLACE,
            "field_change": SAME_FIELD,
        }
        | fields
    )


def _ask(
    status,
    indices,
    *,
    ask="x",
    similar="",
    required=True,
    next_step="",
    terms=(),
    either=False,
):
    return AskClassification(
        terms=list(terms),
        either_is_enough=either,
        could_show_in=[],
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


def resolve(asks, lines):
    return jd_match.resolve(_classes(asks), lines)


def test_have_needs_a_work_line(lines):
    rows = resolve(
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
    rows = resolve(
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


def test_skills_read_as_the_user_edited_them():
    """Misfire: a skill added to the skills row showed in the PDF, but
    "calculate again" still said it was missing. Job match now reads the
    skills section exactly as the export renders it."""
    from app.models import ApprovedFix

    added = ApprovedFix(
        where="skills", original="Python, Kafka", revised="Python, Rust"
    )
    new_row = ApprovedFix(where="skills", original="__add-skills-0__", revised="Go")
    skills = [
        line.text
        for line in build_cv_lines(_cv(), [added, new_row])
        if line.kind == "skill"
    ]
    assert skills == ["Python", "Rust", "Go"]


def test_skills_are_quoted_as_the_candidate_wrote_them(lines):
    """Not the parser's names ("Python (Programming Language)"), and never
    a skill it inferred from prose ("Water Supply")."""
    assert [line.text for line in lines if line.kind == "skill"] == ["Python", "Kafka"]


def test_a_downgraded_row_does_not_keep_the_failed_claim(lines):
    """Live misfire 2026-12-24: a row the code moved to "Not in your CV"
    still said the work showed "payments domain familiarity"."""
    claim = _ask("close", [4], ask="Payments")  # cites only a skill
    claim.note = "Work shows payments domain familiarity."
    row = resolve([claim], lines).asks[0]
    assert row.status == "listed"
    assert row.note == "Named in your skills or summary, but no work line shows it."


def test_made_up_line_numbers_are_dropped(lines):
    row = resolve([_ask("have", [99])], lines).asks[0]
    assert row.status == "missing"
    assert row.lines == []


def test_required_asks_come_first_and_counts_add_up(lines):
    result = resolve(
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
        "could_show_in",
        # names from the post, used only by code to search the work lines;
        # never shown as something to add
        "terms",
        "either_is_enough",
    }


def test_next_steps_are_for_gaps_only(lines):
    rows = resolve(
        [
            _ask("have", [1], ask="Python APIs", next_step="Keep going"),
            _ask("missing", [], ask="Rust", next_step="Build a small CLI tool in Rust"),
        ],
        lines,
    ).asks
    assert rows[0].next_step is None
    assert rows[1].next_step == "Build a small CLI tool in Rust"


def test_no_step_beats_a_generic_one(lines):
    """Seen live: "take a short course" offered for a degree and for
    mentoring. With no fitting step from the model, the row shows none."""
    rows = resolve(
        [_ask("have", [4], ask="Kafka", next_step="")],  # skills only -> listed
        lines,
    ).asks
    assert rows[0].status == "listed"
    assert rows[0].next_step is None


def test_notes_and_steps_never_carry_an_em_dash(lines):
    """Enforced in code, so the prompt needn't spend words on it."""
    ask = _ask("missing", [], ask="Go", next_step="Try Go \u2014 build a small API")
    ask.note = "Not in your work \u2014 nor your skills"
    row = resolve([ask], lines).asks[0]
    assert row.next_step == "Try Go, build a small API"
    assert row.note == "Not in your work, nor your skills"


def test_a_step_naming_a_course_site_is_dropped(lines):
    rows = resolve(
        [_ask("missing", [], ask="Go", next_step="Take the Go course on Udemy")],
        lines,
    ).asks
    assert rows[0].next_step is None


def test_match_endpoint(client, monkeypatch, caplog):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setenv("DISK_CACHE", "")
    monkeypatch.setattr(
        jd_match,
        "classify",
        as_async(
            lambda jd, lines, timeline, candidate: _classes(
                asks=[
                    _ask("have", [1], ask="Python APIs"),
                    _ask("close", [2], ask="AWS", similar="Google Cloud"),
                    _ask("missing", [], ask="Go"),
                ]
            )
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


def test_match_endpoint_pauses_at_the_daily_limit(client, monkeypatch):
    from app import spend

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setattr(spend, "_spent", (spend._today(), spend.DAILY_LIMIT_USD))
    monkeypatch.setattr(
        jd_match, "classify", as_async(lambda *a: pytest.fail("called past the limit"))
    )
    r = client.post("/match", json={"jd_text": JOB_POST, "result": _cv().model_dump()})
    assert r.status_code == 503
    assert r.json()["detail"] == jd_match.MATCH_PAUSED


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
    rows = resolve(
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
    assert rows[0].next_step is None


def test_the_model_sees_each_jobs_dates():
    """Without dates, "5+ years" asks always came back missing."""
    cv = _cv()
    cv.work_experience[0].start_date = "2019-06"
    cv.work_experience[0].end_date = "Present"
    cv.pay_inputs.years_experience = 7.5

    timeline = cv_lines.cv_timeline(cv)

    assert timeline["total_years"] == 7.5
    assert timeline["jobs"] == [
        {"where": "Acme", "title": "Engineer", "dates": "2019-06 to Present"}
    ]


# --- readiness, posted pay, tailoring ----------------------------------------


def _rows(*statuses, required=True):
    return [
        models.MatchedAsk(
            ask=f"ask {i}",
            required=required,
            status=s,
            lines=[],
            similar=None,
            note="",
            next_step=None,
        )
        for i, s in enumerate(statuses)
    ]


def test_readiness_is_the_share_of_asks_the_cv_shows():
    assert readiness.readiness(_rows("have", "have")) == 10
    # 1 + 0.6 + 0.4 + 0 of 4
    assert readiness.readiness(_rows("have", "close", "listed", "missing")) == 5
    assert readiness.readiness(_rows("missing", "missing")) == 0


def test_must_haves_count_double():
    rows = _rows("have") + _rows("missing", required=False)
    assert readiness.readiness(rows) == 7  # 2 of 3


def _pay(low, high, currency="GBP"):
    return models.PostedPay(
        stated=True, low=low, high=high, currency=currency, period="year"
    )


def test_posted_pay_is_shown_only_when_the_post_has_those_numbers():
    post = "Salary: £70,000 - £90k plus equity."
    assert match_facts.checked_pay(_pay(70000, 90000), post) is not None
    assert match_facts.checked_pay(_pay(75000, 90000), post) is None
    assert match_facts.checked_pay(NO_PAY, post) is None

    # "£70k - £90k" read as 70 and 90: code scales it, the prompt doesn't
    # have to explain thousands
    shorthand = match_facts.checked_pay(_pay(70, 90), "Salary: £70k - £90k")
    assert shorthand is not None
    assert (shorthand.low, shorthand.high) == (70000, 90000)


def _tailor_cv():
    return ParseResponse(
        contact={"name": "Jane Doe"},
        work_experience=[
            {
                "employer": "Acme",
                "title": "Engineer",
                "bullets": [
                    "Organised the team offsite",
                    "Ran weekly demos for sales",
                    "Built payment APIs in Python",
                    "Moved the event pipeline to a queue",
                ],
            }
        ],
    )


def test_tailoring_moves_matching_bullets_up_and_cuts_one_nothing_needs():
    lines = build_cv_lines(_tailor_cv())  # 0-3: Acme bullets
    result = jd_match.resolve(
        _classes(
            asks=[
                _ask("have", [2], ask="Payment APIs"),
                _ask("missing", [], ask="Kafka", terms=["Kafka"]).model_copy(
                    update={"could_show_in": [3]}
                ),
            ]
        ),
        lines,
    )
    kinds = {step.kind: step for step in result.tailoring}

    assert kinds["move-up"].where == "Acme"
    assert kinds["move-up"].order[0] == "Built payment APIs in Python"
    assert kinds["move-up"].source == "Built payment APIs in Python"
    assert kinds["ask"].source == "Moved the event pipeline to a queue"
    assert kinds["ask"].title == "Used Kafka here?"
    # the last bullet nothing cites; the cut never touches a cited one
    assert kinds["cut"].source == "Ran weekly demos for sales"


def test_no_move_when_the_matching_bullet_already_leads():
    lines = build_cv_lines(_tailor_cv())
    result = jd_match.resolve(_classes([_ask("have", [0], ask="Team events")]), lines)
    assert all(step.kind != "move-up" for step in result.tailoring)


def test_no_cut_from_a_short_role():
    cv = _tailor_cv()
    cv.work_experience[0].bullets = cv.work_experience[0].bullets[:3]
    result = jd_match.resolve(
        _classes([_ask("have", [0], ask="x")]), build_cv_lines(cv)
    )
    assert all(step.kind != "cut" for step in result.tailoring)


def test_ask_needs_a_real_work_bullet():
    """A skills line or an invented index is never offered as a place to
    edit."""
    lines = build_cv_lines(_cv())  # 3 and 4 are skills lines
    result = jd_match.resolve(
        _classes(
            asks=[
                _ask("missing", [], ask="Kafka", terms=["Kafka"]).model_copy(
                    update={"could_show_in": [4, 99]}
                )
            ]
        ),
        lines,
    )
    assert all(step.kind != "ask" for step in result.tailoring)


def test_tailoring_steps_never_add_words():
    """Every step reuses the CV's own lines: moves list existing bullets,
    cuts and asks point at one."""
    cv = _tailor_cv()
    bullets = set(cv.work_experience[0].bullets)
    result = jd_match.resolve(
        _classes(
            asks=[
                _ask("have", [2], ask="Payment APIs"),
                _ask("missing", [], ask="Kafka", terms=["Kafka"]).model_copy(
                    update={"could_show_in": [3]}
                ),
            ]
        ),
        build_cv_lines(cv),
    )
    for step in result.tailoring:
        assert set(step.order) <= bullets
        assert step.source is None or step.source in bullets


# --- calculate again with the user's edits ---------------------------------


def test_lines_read_as_edited_but_keep_their_original_key():
    from app.checks.text_match import role_label
    from app.models import ApprovedFix

    acme = role_label("Acme", "Engineer")
    fixes = [
        ApprovedFix(
            where=acme,
            rule="edited",
            original="Built payment APIs in Python serving 2M requests a day",
            revised="Built payment APIs in **Python** and Kafka",
        ),
        ApprovedFix(
            where=acme,
            rule="deleted",
            original="Ran the services on Google Cloud with Terraform",
            revised="",
        ),
    ]
    work = [line for line in build_cv_lines(_cv(), fixes) if line.kind == "work"]
    # the model sees the edit, without bold markers; the deleted line is gone
    assert [line.text for line in work] == ["Built payment APIs in Python and Kafka"]
    # tailoring and the preview still know the line by its original text
    assert work[0].bullet == "Built payment APIs in Python serving 2M requests a day"


def test_match_endpoint_compares_the_cv_as_edited(client, monkeypatch):
    from app.checks.text_match import role_label

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setenv("DISK_CACHE", "")
    seen: list[str] = []

    def classify(jd, lines, timeline, candidate):
        seen.extend(line.text for line in lines)
        seen.append(f"level={candidate['level']}")
        return _classes([_ask("missing", [], ask="Go")])

    monkeypatch.setattr(jd_match, "classify", as_async(classify))
    fix = {
        "where": role_label("Acme", "Engineer"),
        "rule": "edited",
        "original": "Ran the services on Google Cloud with Terraform",
        "revised": "Ran the services on Google Cloud with Terraform and Go",
    }
    body = {
        "jd_text": JOB_POST,
        "result": _cv().model_dump(),
        "fixes": [fix],
        "profile": {"level": "senior", "role": "backend"},
    }
    assert client.post("/match", json=body).status_code == 200
    assert "Ran the services on Google Cloud with Terraform and Go" in seen
    # next steps are fitted to the level they told us
    assert "level=senior" in seen


def test_a_field_change_is_shown_only_when_both_fields_are_named():
    change = FieldChange(
        is_change=True, from_field="backend engineering", to_field="AI safety research"
    )
    result = jd_match.resolve(_classes([], field_change=change), [], "post")
    assert result.field_change == change
    half = FieldChange(is_change=True, from_field="backend engineering", to_field=" ")
    assert (
        jd_match.resolve(_classes([], field_change=half), [], "post").field_change
        is None
    )
    assert jd_match.resolve(_classes([]), [], "post").field_change is None


# --- what the post says about the job ---------------------------------------

POST = (
    "Senior Backend Engineer at Lumen Pay, Berlin. You need 5+ years with "
    "Python. Your hiring manager is Dana Kowalski. Questions? jobs@lumenpay.io"
)


def _place(**kw):
    base = {
        "country_code": "",
        "city": "",
        "years_asked": None,
        "level": "",
        "title": "",
    }
    return models.JobPlace(**(base | kw))


def test_job_facts_keep_only_what_the_post_says():
    facts = match_facts.job_facts(
        _place(country_code="de", city="Berlin", years_asked=5),
        POST,
    )
    assert facts.country_code == "DE"
    assert facts.city == "Berlin"
    assert facts.years == 5


def test_a_us_job_gets_its_state_from_the_city_or_the_post():
    post = "Backend engineer in Austin, TX. Hybrid."
    facts = match_facts.job_facts(_place(country_code="US", city="Austin"), post)
    assert facts.us_state == "TX"
    # a word like "IN" or "OR" in a sentence is not a state
    plain = "We work IN small teams OR alone. Remote across the US."
    assert match_facts.job_facts(_place(country_code="US"), plain).us_state is None
    # only for US jobs
    assert match_facts.job_facts(_place(country_code="AU"), post).us_state is None


def test_job_facts_drop_a_place_or_years_the_post_does_not_give():
    facts = match_facts.job_facts(
        _place(city="Munich", country_code="Germany", years_asked=8),
        POST,
    )
    assert facts.city is None
    assert facts.country_code is None
    # 8 isn't stated, and no level was given
    assert facts.years is None


def test_a_title_level_stands_in_for_unstated_years():
    facts = match_facts.job_facts(_place(level="senior"), "Senior engineer, Berlin")
    assert facts.years == match_facts.LEVEL_YEARS["senior"]


def test_work_mode_is_read_from_the_post_by_code():
    from app.match.facts import work_mode

    assert work_mode("Hybrid: 3 days a week in our London office") == (
        "Hybrid, 3 days a week in office"
    )
    assert work_mode("This role is fully remote across the EU.") == "Remote"
    assert work_mode("Not remote. You'll work on-site in Vienna.") == "On-site"
    assert work_mode("We build payment systems in Go.") is None


def test_a_tool_a_work_line_names_is_never_called_missing(lines):
    """Seen live: CI/CD filed as skills-only next to a CI/CD pipeline bullet.
    A name in a work line is proof code can check."""
    rows = resolve(
        [_ask("listed", [3], ask="Terraform for infrastructure", terms=["Terraform"])],
        lines,
    ).asks
    assert rows[0].status == "have"
    assert [line.index for line in rows[0].lines] == [2]
    assert rows[0].next_step is None


def test_half_a_combined_ask_is_close(lines):
    """Seen live: "Python and PyTorch" missing for a CV full of Python."""
    rows = resolve(
        [_ask("missing", [], ask="Python and PyTorch", terms=["Python", "PyTorch"])],
        lines,
    ).asks
    assert rows[0].status == "close"
    assert rows[0].similar == "Python"
    assert rows[0].note == "Your work shows Python, not PyTorch."


def test_either_name_is_enough_when_the_post_says_or(lines):
    rows = resolve(
        [
            _ask(
                "missing",
                [],
                ask="Terraform or Pulumi",
                terms=["Terraform", "Pulumi"],
                either=True,
            )
        ],
        lines,
    ).asks
    assert rows[0].status == "have"


def test_short_names_match_case_and_one_letter_names_are_skipped(lines):
    found, _ = jd_match._named_in_work(["GO", "C", "python"], lines)
    assert found == ["python"]


def test_tailoring_is_capped_and_asks_name_the_tool():
    data = _cv().model_dump()
    data["work_experience"] = [
        {
            "employer": f"Co{i}",
            "title": "Engineer",
            "bullets": [f"Did thing {i}a", f"Built Python thing {i}b"],
        }
        for i in range(4)
    ]
    lines = build_cv_lines(ParseResponse.model_validate(data))
    work = [line.index for line in lines if line.kind == "work"]
    rows = jd_match.resolve(
        _classes(
            asks=[
                _ask("have", [w for w in work if w % 2 == 0], ask="Python"),
                *[
                    AskClassification(
                        ask=f"Kafka {i}",
                        required=True,
                        status="missing",
                        line_indices=[],
                        similar="",
                        note="n",
                        next_step="",
                        could_show_in=[work[i]],
                        terms=[f"Kafka{i}"],
                        either_is_enough=False,
                    )
                    for i in range(4)
                ],
            ]
        ),
        lines,
    )
    kinds = [t.kind for t in rows.tailoring]
    assert kinds.count("move-up") <= 2 and kinds.count("ask") <= 2
    asks = [t.title for t in rows.tailoring if t.kind == "ask"]
    assert asks and all(
        t.startswith("Used Kafka") and t.endswith(" here?") for t in asks
    )


def _titled(title):
    data = _cv().model_dump()
    data["work_experience"][0]["title"] = title
    return ParseResponse.model_validate(data)


def test_latest_title_of_a_different_kind_is_flagged():
    """Recruiter tools often filter on the latest title only."""
    check = match_facts.title_check(
        "Frontend Engineer", "Senior Backend Engineer", "senior"
    )
    assert check is not None
    assert check.reason == "a different kind of role"


def test_full_stack_and_generic_titles_are_not_flagged():
    assert (
        match_facts.title_check("Full-stack Engineer", "Backend Engineer", "") is None
    )
    assert match_facts.title_check("Software Engineer", "Backend Engineer", "") is None


def test_a_junior_title_for_a_senior_job_is_flagged():
    check = match_facts.title_check(
        "Junior Developer", "Senior Software Engineer", "senior"
    )
    assert check is not None
    assert check.reason == "a more junior title"


def test_the_check_reads_the_title_as_edited():
    from app.checks.text_match import role_label
    from app.models import ApprovedFix

    cv = _titled("Frontend Engineer")
    assert cv_lines.latest_title(cv) == "Frontend Engineer"
    fix = ApprovedFix(
        where=role_label("Acme", "Frontend Engineer"),
        original="Frontend Engineer",
        revised="Full-stack Engineer",
    )
    assert cv_lines.latest_title(cv, [fix]) == "Full-stack Engineer"

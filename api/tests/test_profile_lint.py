"""Rules that read the candidate's answers (level, target role).

Unset answers must reproduce the report as it was before the questions
existed; each answer must change something a reader can see, or asking it
is noise.
"""

from app.models import Finding, ParseResponse, Profile, Project
from app.services.mapper import map_resume
from app.services.profile_lint import detect_profile
from app.services.report import deterministic_findings
from app.services.score import compute_score
from tests.test_content_lint import _doc

NO_NUMBERS = [
    "Built the payments dashboard for the finance team",
    "Owned the deploy pipeline and the on-call rotation",
]


def _pages(n: int) -> dict:
    return {"pages": [{"width": 612, "height": 792} for _ in range(n)]}


def _parsed(
    *, pages: int = 1, title: str = "Engineer", summary: str | None = None
) -> tuple[dict, ParseResponse]:
    doc = _doc(NO_NUMBERS, meta=_pages(pages))
    parsed = map_resume(doc)
    parsed.work_experience[0].title = title
    parsed.summary = summary
    return doc, parsed


def _rules(findings) -> dict[str, str]:
    return {f.rule: f.severity for f in findings}


def test_no_answers_judge_the_cv_as_before():
    doc, parsed = _parsed(pages=2)
    assert _rules(detect_profile(doc, parsed, Profile())) == {"no-metric": "warning"}
    doc, parsed = _parsed(pages=3)
    assert "page-count" in _rules(detect_profile(doc, parsed, Profile()))


def test_junior_changes_page_length_numbers_and_projects():
    doc, parsed = _parsed(pages=2)
    junior = Profile(level="junior")
    findings = detect_profile(doc, parsed, junior)

    assert _rules(findings) == {
        "no-metric": "info",  # expected less early on
        "no-projects": "warning",
        "page-count": "info",  # 2 pages is long for a junior
    }
    assert "junior" in next(f for f in findings if f.rule == "page-count").message

    parsed.projects = [Project(name="Expense splitter")]
    assert "no-projects" not in _rules(detect_profile(doc, parsed, junior))


def test_senior_keeps_two_pages_and_needs_numbers():
    doc, parsed = _parsed(pages=2)
    assert _rules(detect_profile(doc, parsed, Profile(level="senior"))) == {
        "no-metric": "warning"
    }


def test_a_title_naming_another_role_is_flagged_once():
    doc, parsed = _parsed(
        title="Senior Frontend Engineer",
        summary="Frontend engineer with 5 years in React. Moving to APIs.",
    )
    off = [
        f
        for f in detect_profile(doc, parsed, Profile(role="backend"))
        if f.rule == "off-target-title"
    ]
    assert len(off) == 1
    assert off[0].field_path == "work_experience[0].title"
    assert off[0].message == (
        "You're applying for backend roles, but your latest title reads "
        '"Senior Frontend Engineer".'
    )


def test_the_summary_is_checked_when_the_title_names_no_role():
    doc, parsed = _parsed(
        title="Software Engineer", summary="Mobile engineer shipping iOS apps."
    )
    off = [
        f
        for f in detect_profile(doc, parsed, Profile(role="ml"))
        if f.rule == "off-target-title"
    ]
    assert [f.field_path for f in off] == ["summary"]


def test_matching_generic_and_full_stack_titles_pass():
    cases = [
        ("Senior Backend Engineer", "backend"),
        ("Software Engineer", "backend"),  # names no role: never off target
        ("Full-Stack Engineer", "backend"),  # full-stack covers both halves
        ("Frontend Engineer", "fullstack"),
    ]
    for title, role in cases:
        doc, parsed = _parsed(title=title)
        found = detect_profile(doc, parsed, Profile(role=role))
        assert "off-target-title" not in _rules(found), (title, role)


def _report(doc: dict) -> ParseResponse:
    """The report the way /parse builds it, before any answers."""
    parsed = map_resume(doc)
    parsed.findings = deterministic_findings(doc, parsed)
    parsed.score = compute_score(parsed)
    parsed.raw = doc
    return parsed


def test_recheck_swaps_only_the_profile_rules(client):
    doc = _doc(["Responsible for " + NO_NUMBERS[0], NO_NUMBERS[1]], meta=_pages(2))
    report = _report(doc)
    others = [f for f in report.findings if f.rule not in {"no-metric", "page-count"}]

    r = client.post(
        "/recheck",
        json={"result": report.model_dump(), "profile": {"level": "junior"}},
    )
    assert r.status_code == 200
    rechecked = r.json()
    rules = {f["rule"]: f["severity"] for f in rechecked}
    assert rules["no-metric"] == "info"
    assert rules["page-count"] == "info"
    assert rules["no-projects"] == "warning"
    # everything else comes back as it was, weak-opener included
    assert [f for f in rechecked if f["rule"] in {o.rule for o in others}] == [
        o.model_dump() for o in others
    ]

    # answering again replaces, never stacks
    report.findings = [Finding(**f) for f in rechecked]
    again = client.post(
        "/recheck",
        json={"result": report.model_dump(), "profile": {"level": "senior"}},
    ).json()
    assert sorted(f["rule"] for f in again).count("no-metric") == 1
    assert "no-projects" not in {f["rule"] for f in again}

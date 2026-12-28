"""Mis-parse detection: the rules that make the preview worth showing."""

import copy

import pytest

from app.checks.parse_signals import detect_signals
from app.parsing.mapper import map_resume


def _signals(doc):
    return detect_signals(doc, map_resume(doc))


def test_sample_cv_signals(sample_doc):
    signals = _signals(sample_doc)
    by_path = {s.field_path for s in signals}

    # missing essentials: the sample CV has no phone number
    assert "contact.phone" in by_path

    # The parser's own confidence is not a finding: across 31 CVs it fired
    # 33 times, nearly always on a correct read (2026-12-27).
    assert not any("confident" in s.message for s in signals)

    # The parser's skill taxonomy is not the candidate's problem. On
    # 2026-12-24 "LLMs:" read as "LMMS" was reported as a CV error; across
    # 31 CVs 255 such renames were reported, our own exports included.
    assert not any(s.field_path.startswith("skills") for s in signals)

    # sorted most-severe first
    order = {"error": 0, "warning": 1, "info": 2}
    severities = [order[s.severity] for s in signals]
    assert severities == sorted(severities)


def test_employer_title_swap_heuristics():
    doc = {
        "data": {
            "workExperience": [
                {
                    "organization": "Senior Software Engineer",
                    "jobTitle": "Stripe Inc",
                    "dates": {"startDate": "2021-01-01"},
                    "jobDescription": "• Did things at scale for years",
                }
            ]
        }
    }
    messages = [s.message for s in _signals(doc)]
    assert any("reads like a job title" in m for m in messages)
    assert any("looks like a company name" in m for m in messages)


def test_no_swap_false_positive_on_real_cv(sample_doc):
    messages = [s.message for s in _signals(sample_doc)]
    assert not any("reads like a job title" in m for m in messages)


def test_skill_renames_are_never_findings(sample_doc):
    """A real CV listed "LLMs", which this parser files as "LMMS" (a music
    app). A taxonomy quirk the candidate can't fix and most ATSs never apply:
    never reported, never scored."""
    doc = copy.deepcopy(sample_doc)
    doc["data"]["skill"].append(
        {"raw": "LLMs", "parsed": {"name": "LMMS", "isSoftware": True}}
    )
    signals = _signals(doc)
    assert not any("LMMS" in s.message for s in signals)
    assert not any(s.field_path.startswith("skills") for s in signals)


def test_corpus_invariants():
    """Every fixture must map and detect without crashing, sorted by severity."""
    import json

    from tests.conftest import FIXTURES

    order = {"error": 0, "warning": 1, "info": 2}
    fixtures = sorted(FIXTURES.glob("*_parse.json"))
    if not fixtures:
        # Real CVs are PII and stay out of git, so CI never has them. This
        # used to assert instead, which failed every CI run from August and
        # with it skipped the deploy-api job.
        pytest.skip("no local fixtures (real CVs are kept out of git)")
    for path in fixtures:
        doc = json.loads(path.read_text())
        parsed = map_resume(doc)
        signals = detect_signals(doc, parsed)
        assert parsed.contact.name, path.name
        severities = [order[s.severity] for s in signals]
        assert severities == sorted(severities), path.name


def test_duplicate_entries_are_flagged():
    """First seen on a DOCX CV where every education entry came out twice."""
    doc = {
        "data": {
            "education": [
                {
                    "organization": "Northeastern University",
                    "accreditation": {"education": "MS"},
                },
                {
                    "organization": "Northeastern University",
                    "accreditation": {"education": "MS"},
                },
            ],
            "workExperience": [
                {
                    "organization": "Acme",
                    "jobTitle": "Engineer",
                    "dates": {"startDate": "2020-01-01"},
                },
                {
                    "organization": "Acme",
                    "jobTitle": "Engineer",
                    "dates": {"startDate": "2020-01-01"},
                },
            ],
        }
    }
    messages = [s.message for s in _signals(doc) if "appears twice" in s.message]
    assert len(messages) == 2
    assert any("Northeastern" in m for m in messages)
    assert any("Acme" in m for m in messages)


def test_legitimate_repeats_are_not_duplicates():
    doc = {
        "data": {
            "education": [
                # BS and MS from the same school: not a duplicate
                {"organization": "MIT", "accreditation": {"education": "BS"}},
                {"organization": "MIT", "accreditation": {"education": "MS"}},
            ],
            "workExperience": [
                # a return stint with different dates: not a duplicate
                {
                    "organization": "Acme",
                    "jobTitle": "Engineer",
                    "dates": {"startDate": "2018-01-01", "endDate": "2019-01-01"},
                },
                {
                    "organization": "Acme",
                    "jobTitle": "Engineer",
                    "dates": {"startDate": "2021-01-01", "isCurrent": True},
                },
            ],
        }
    }
    assert not any("appears twice" in s.message for s in _signals(doc))


def test_missing_contact_essentials_are_errors():
    signals = _signals({"data": {}})
    paths = {s.field_path: s.severity for s in signals}
    assert paths["contact.name"] == "error"
    assert paths["contact.email"] == "error"
    assert paths["contact.phone"] == "warning"


def test_even_a_cross_domain_rename_is_not_a_finding():
    """ "Lovable," (the app builder) was filed as "Water Supply", an Energy
    and Utilities skill. It used to be the flagship error; it is the
    parser's taxonomy, and the candidate wrote the right word."""
    doc = {
        "data": {
            "name": {"raw": "Jane Doe"},
            "emails": ["j@e.com"],
            "workExperience": [],
            "education": [],
            "skill": [
                {
                    "raw": "Lovable,",
                    "parsed": {
                        "name": "Water Supply",
                        "category": "Energy and Utilities",
                    },
                }
            ],
        }
    }
    signals = _signals(doc)
    assert not any(s.field_path.startswith("skills") for s in signals)


def _project_doc(title, description):
    return {
        "project": [
            {
                "parsed": {
                    "projectTitle": {"raw": title} if title else None,
                    "projectDescription": {"raw": description},
                }
            }
        ]
    }


def test_a_project_linking_to_something_else_reads_as_two_merged():
    """The live misfire on 2026-08-11: Affinda read VisProbe and CVLinter as
    one project, so one name was lost and its bullet was filed under the
    other. A project links to itself; a link to anything else inside its
    text means it swallowed a neighbour."""
    from app.checks.parse_signals import _project_signals
    from app.parsing.mapper import map_resume

    doc = _project_doc(
        "VisProbe",
        "(github.com/jordan/visprobe)\n"
        "Open-source Python package with two evaluation modes. "
        "(https://cvlinter.com)\n"
        "Built and deployed a CV linter for software engineers.",
    )
    parsed = map_resume({"data": doc})
    signals = _project_signals(doc, parsed)

    merged = [s for s in signals if s.rule == "projects-merged"]
    assert len(merged) == 1
    assert "cvlinter.com" in merged[0].message
    assert merged[0].severity == "error"


def test_a_project_that_only_links_to_itself_is_fine():
    """Zero false positives across the 23 corpus CVs with projects; this is
    the shape that must stay quiet."""
    from app.checks.parse_signals import _project_signals
    from app.parsing.mapper import map_resume

    doc = _project_doc(
        "Meshpad",
        "Open source collaborative whiteboard with CRDT sync "
        "(github.com/jordan/meshpad)",
    )
    parsed = map_resume({"data": doc})
    assert [s.rule for s in _project_signals(doc, parsed)] == []


def test_a_project_with_content_but_no_name_is_flagged():
    from app.checks.parse_signals import _project_signals
    from app.parsing.mapper import map_resume

    doc = _project_doc(None, "Shipped a thing that worked")
    parsed = map_resume({"data": doc})
    signals = _project_signals(doc, parsed)
    assert [s.rule for s in signals] == ["project-missing-name"]


def test_open_source_credits_are_not_judged_as_jobs():
    """Seen 2026-12-27: one CV got 13 "no dates" and "no bullets" findings
    from its list of open-source projects, which the parser filed as jobs."""
    from app.models import ParseResponse

    parsed = ParseResponse(
        contact={"name": "J", "email": "j@e.com", "phone": "1"},
        work_experience=[
            {"employer": "scrcpy, Github", "title": "Contributor"},
            {"employer": "Acme", "title": "Engineer"},
        ],
    )
    paths = {s.field_path for s in detect_signals({"data": {}}, parsed)}
    assert "work_experience[0].dates" not in paths
    assert "work_experience[0].bullets" not in paths
    assert "work_experience[1].dates" in paths  # a real job still is


def test_a_name_wrapped_onto_two_lines_is_one_line():
    doc = {
        "data": {
            "workExperience": [
                {
                    "workExperienceOrganization": {
                        "raw": "Akamai Technologies, Platform\nTeam",
                        "parsed": "Akamai Technologies, Platform\nTeam",
                    },
                    "workExperienceJobTitle": {"raw": "SRE", "parsed": "SRE"},
                }
            ]
        }
    }
    job = map_resume(doc).work_experience[0]
    assert job.employer == "Akamai Technologies, Platform Team"

"""Mis-parse detection: the rules that make the preview worth showing."""

import pytest

from app.services.findings import detect_signals
from app.services.mapper import map_resume


def _signals(doc):
    return detect_signals(doc, map_resume(doc))


def test_real_fixture_signals(sample_doc):
    signals = _signals(sample_doc)
    errors = [s for s in signals if s.severity == "error"]
    by_path = {s.field_path for s in signals}
    skill_msgs = " | ".join(
        s.message for s in signals if s.field_path.startswith("skills")
    )

    # missing essentials
    assert "contact.phone" in by_path
    assert any(
        s.field_path == "contact.location" and s.severity == "info" for s in signals
    )
    assert "education[2].dates" in by_path  # undated Hacettepe entry

    # Affinda's own low confidence on the mangled majors
    assert any("63% confident" in s.message for s in signals)

    # skill normalization howlers are errors
    assert len(errors) == 6
    for wrong in (
        "Microsoft Office",
        "Good Clinical Practices",
        "Linux Kernel",
        "Vector Graphics",
    ):
        assert wrong in skill_msgs

    # correct normalizations are NOT flagged
    assert "Amazon Web Services" not in skill_msgs  # AWS acronym
    assert '"C++"' not in skill_msgs
    assert "RESTful" not in skill_msgs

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


def test_prose_fragment_skills_are_suppressed(baris_doc):
    """Corpus CV #2: no skills section, so every skill comes from prose.
    Generic lowercase fragments must not be flagged at all."""
    signals = _signals(baris_doc)
    skill_msgs = [s for s in signals if s.field_path.startswith("skills")]
    messages = " | ".join(s.message for s in skill_msgs)

    # lowercase prose fragments Affinda invented skills from — suppressed
    assert '"data"' not in messages  # was flagged as "Audio Transcription"
    assert '"user"' not in messages  # was flagged as "Authentications"
    assert '"large"' not in messages  # was flagged as "Big Data"
    assert '"inference systems"' not in messages

    # real terms that were misread stay visible as quiet notes
    assert "LMMS" in messages  # LLMs -> LMMS (a music app)
    assert all(s.severity == "info" for s in skill_msgs)  # nothing explicit

    # note volume is manageable, not a wall of 20
    assert len(skill_msgs) <= 12, messages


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


def test_lovable_to_water_supply_is_cross_domain_error():
    """Live misfire: "Lovable," (the app builder, absent from the EMSI
    taxonomy) fuzzy-matched to "Water Supply" (~ "Potable"). Cross-domain
    normalizations of explicitly listed skills are errors with the
    category named in the message."""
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
    from app.services.mapper import map_resume

    parsed = map_resume(doc)
    signals = detect_signals(doc, parsed)
    misreads = [s for s in signals if s.field_path.startswith("skills[")]
    assert len(misreads) == 1
    assert misreads[0].severity == "error"
    assert "Energy and Utilities skill" in misreads[0].message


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
    from app.services.findings import _project_signals
    from app.services.mapper import map_resume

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
    from app.services.findings import _project_signals
    from app.services.mapper import map_resume

    doc = _project_doc(
        "Meshpad",
        "Open source collaborative whiteboard with CRDT sync "
        "(github.com/jordan/meshpad)",
    )
    parsed = map_resume({"data": doc})
    assert [s.rule for s in _project_signals(doc, parsed)] == []


def test_a_project_with_content_but_no_name_is_flagged():
    from app.services.findings import _project_signals
    from app.services.mapper import map_resume

    doc = _project_doc(None, "Shipped a thing that worked")
    parsed = map_resume({"data": doc})
    signals = _project_signals(doc, parsed)
    assert [s.rule for s in signals] == ["project-missing-name"]

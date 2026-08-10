"""The parse score v2: coverage-scaled, diminishing-returns roll-up of signals."""

from app.models import Finding, ParseResponse
from app.services.findings import detect_signals
from app.services.mapper import map_resume
from app.services.score import compute_score


def _scored(doc):
    parsed = map_resume(doc)
    parsed.findings = detect_signals(doc, parsed)
    parsed.score = compute_score(parsed)
    return parsed


def _cv(n_roles=1, undated_roles=0, raw_text=""):
    """Synthetic parsed doc with n_roles, of which undated_roles lack dates."""
    roles = []
    for i in range(n_roles):
        role = {
            "organization": f"Company {i}",
            "jobTitle": "Software Engineer",
            "jobDescription": "• Built and shipped things across several teams",
        }
        if i >= undated_roles:
            role["dates"] = {"startDate": "2021-01-01", "isCurrent": True}
        roles.append(role)
    return {
        "data": {
            "name": {"raw": "Jane Doe"},
            "emails": ["jane@example.com"],
            "phoneNumbers": ["+1 555 0100"],
            "location": {"formatted": "Boston, MA"},
            "workExperience": roles,
            "education": [
                {
                    "organization": "MIT",
                    "accreditation": {"education": "BS Computer Science"},
                    "dates": {"startDate": "2017-09-01", "endDate": "2021-06-01"},
                }
            ],
            "skills": [{"name": "Python"}],
            "rawText": raw_text,
        }
    }


def test_real_fixture_score(sample_doc):
    parsed = _scored(sample_doc)
    score = parsed.score

    assert score.method_version == "parse-score/v2"
    assert 75 <= score.overall <= 92  # good CV, real skill corruption

    by_name = {s.section: s for s in score.sections}
    assert by_name["experience"].score == 100
    # six misread skills leave a visible dent but not a hard zero
    assert 50 <= by_name["skills"].score <= 80
    # every deducted point is itemized, one deduction per signal
    itemized = sum(len(s.deductions) for s in score.sections)
    assert itemized == len(parsed.findings)
    # weights over present sections sum to 1
    assert abs(sum(s.weight for s in score.sections) - 1.0) < 0.001


def test_clean_parse_scores_100():
    score = _scored(_cv()).score
    assert score.overall == 100
    assert score.grade == "A"
    assert score.advisories == []


def test_coverage_scaling_rewards_partial_fixes():
    """Fixing 4 of 5 undated roles must move the score."""
    all_undated = _scored(_cv(n_roles=5, undated_roles=5)).score
    one_undated = _scored(_cv(n_roles=5, undated_roles=1)).score

    def experience(s):
        return next(x for x in s.sections if x.section == "experience")

    assert experience(one_undated).score > experience(all_undated).score
    assert one_undated.overall > all_undated.overall


def test_diminishing_returns_never_hard_zero():
    """More problems keep lowering the score, but it stays discriminating."""
    signals = [
        Finding(
            rule="skill-misread",
            field_path="skills[0]",
            severity="error",
            detected_value="x",
            message="m",
            why_it_matters="w",
        )
    ]
    parsed = ParseResponse(
        contact={"name": "J", "email": "j@e.com"},
        work_experience=[{"employer": "A", "title": "B", "bullets": ["x" * 30]}],
        education=[{"institution": "MIT"}],
        skills_flat=["Python"],
    )
    scores = []
    for n in (2, 3, 4):
        parsed.findings = signals * n
        skills = next(
            s for s in compute_score(parsed).sections if s.section == "skills"
        )
        scores.append(skills.score)
    # v1 clipped all of these to an identical 0; v2 stays discriminating
    assert scores[0] > scores[1] > scores[2] > 0


def test_confidence_modulates_damage():
    def signal(conf):
        return Finding(
            rule="unparsed-degree",
            field_path="education[0].degree",
            severity="warning",
            detected_value="x",
            message="m",
            why_it_matters="w",
            affects_single_item=True,
            confidence=conf,
        )

    parsed = ParseResponse(
        contact={"name": "J", "email": "j@e.com"},
        work_experience=[{"employer": "A", "title": "B", "bullets": ["x" * 30]}],
        education=[{"institution": "MIT"}],
        skills_flat=["Python"],
    )

    def education_score(conf):
        parsed.findings = [signal(conf)]
        return next(
            s for s in compute_score(parsed).sections if s.section == "education"
        ).score

    assert education_score(0.40) < education_score(0.74)


def test_parse_failure_vs_genuine_absence():
    # Heading in raw text but nothing extracted -> heavy parse failure
    failed = _scored(
        {
            "data": {
                "name": {"raw": "Jane Doe"},
                "emails": ["j@e.com"],
                "education": [{"organization": "MIT"}],
                "skills": [{"name": "Python"}],
                "rawText": "Jane Doe EXPERIENCE Acme Corp 2020-2024 EDUCATION MIT SKILLS Python",
            }
        }
    ).score
    experience = next(s for s in failed.sections if s.section == "experience")
    assert experience.score <= 10
    assert "couldn't extract it" in experience.deductions[0].message

    # No heading either -> genuinely absent: excluded + advisory, not penalized
    absent = _scored(
        {
            "data": {
                "name": {"raw": "Jane Doe"},
                "emails": ["j@e.com"],
                "education": [{"organization": "MIT"}],
                "skills": [{"name": "Python"}],
                "rawText": "Jane Doe EDUCATION MIT SKILLS Python",
            }
        }
    ).score
    assert all(s.section != "experience" for s in absent.sections)
    assert any("No experience section detected" in a for a in absent.advisories)
    assert abs(sum(s.weight for s in absent.sections) - 1.0) < 0.001


def test_content_lane_never_affects_score(sample_doc):
    """The architectural promise: content lint is a separate lane."""
    parsed = _scored(sample_doc)
    baseline = parsed.score.overall

    parsed.findings = [
        *parsed.findings,
        Finding(
            lane="content",
            rule="no-metric",
            field_path="work_experience[0].bullets",
            severity="error",
            detected_value="x",
            message="content lint finding",
            why_it_matters="w",
            affects_single_item=True,
        ),
    ]
    assert compute_score(parsed).overall == baseline


def test_projects_absence_is_silent():
    score = _scored(_cv()).score
    assert all(s.section != "projects" for s in score.sections)
    assert not any("projects" in a for a in score.advisories)

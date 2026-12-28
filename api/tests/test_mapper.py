"""Mapping Affinda's document JSON into our ParseResponse shape."""

from app.parsing.mapper import map_resume


def test_maps_the_sample_cv(sample_doc):
    p = map_resume(sample_doc)

    assert p.contact.name == "Jordan Reyes"
    assert p.contact.email == "jordan.reyes@example.com"
    assert p.contact.location == "Berlin, Germany"
    assert len(p.contact.websites) == 2
    assert (p.summary or "").startswith("Passionate full-stack engineer")

    assert len(p.work_experience) == 2
    job = p.work_experience[0]
    assert (job.employer, job.title) == ("Nova Analytics", "Senior Software Engineer")
    assert job.end_date == "Present"
    assert len(job.bullets) == 3

    assert p.education[0].field_of_study == "Computer Science"
    assert p.projects[0].name == "Meshpad"

    # skills are deduplicated for display
    assert len(p.skills_flat) == len({s.lower() for s in p.skills_flat})

    assert p.raw == sample_doc


def test_tolerates_older_field_names():
    doc = {
        "data": {
            "name": {"raw": "Jane Doe"},
            "emails": ["jane@example.com"],
            "workExperience": [
                {
                    "organization": "Stripe",
                    "jobTitle": "Engineer",
                    "dates": {"startDate": "2021-03-01", "isCurrent": True},
                    "jobDescription": "• Did things",
                }
            ],
            "skills": [{"name": "Python"}],
        }
    }
    p = map_resume(doc)
    assert p.contact.name == "Jane Doe"
    assert p.work_experience[0].employer == "Stripe"
    assert p.work_experience[0].end_date == "Present"
    assert p.skills_flat == ["Python"]


def test_tolerates_empty_data():
    p = map_resume({"data": None})
    assert p.contact.name is None
    assert p.work_experience == []


def test_project_url_drops_the_punctuation_wrapped_around_it():
    """CVs write links in brackets or at the end of a sentence. Keeping the
    bracket exports a broken href and renders a stray one."""
    from app.parsing.mapper import _url_in

    assert _url_in("Whiteboard app (github.com/jordanreyes/meshpad)") == (
        "github.com/jordanreyes/meshpad"
    )
    assert _url_in("Docs at https://example.com/docs.") == "https://example.com/docs"
    assert _url_in("See github.com/a/b, then the demo") == "github.com/a/b"
    assert _url_in("no link here") is None
    # a path that legitimately ends in a slash is left alone
    assert _url_in("https://example.com/x/") == "https://example.com/x/"


def test_labels_drop_the_separator_extraction_left_attached():
    """A CV writing "Software Engineer, Akkio" comes back with the comma
    stuck to the title, and the template adds its own when it joins the two,
    so the export read "Software Engineer,, Akkio". Live misfire 2026-08-10."""
    from app.parsing.mapper import _label

    assert _label("Software Engineer,") == "Software Engineer"
    assert _label("Senior Frontend Engineer, ") == "Senior Frontend Engineer"
    assert (
        _label("Northeastern University London -") == "Northeastern University London"
    )
    assert _label("Acme Inc.") == "Acme Inc."  # a real abbreviation survives
    assert _label("Ph.D.") == "Ph.D."
    assert _label(",") is None
    assert _label(None) is None


def test_work_and_education_labels_are_cleaned(sample_doc):
    from app.parsing.mapper import map_resume

    parsed = map_resume(sample_doc)
    for job in parsed.work_experience:
        for field in (job.title, job.employer):
            assert field is None or field == field.strip(" ,;:·|–—-")
    for edu in parsed.education:
        for field in (edu.institution, edu.degree):
            assert field is None or field == field.strip(" ,;:·|–—-")


def test_a_project_bullet_that_is_only_the_link_is_dropped():
    """The template shows the project's link beside its name, so a bullet
    carrying the same link renders it twice. Extraction puts the URL on its
    own line, which is how that happened live on 2026-08-11."""
    from app.parsing.mapper import _map_projects

    doc = {
        "project": [
            {
                "parsed": {
                    "projectTitle": {"raw": "VisProbe"},
                    "projectDescription": {
                        "raw": "(github.com/jordanreyes/meshpad)\n"
                        "Open-source Python package with two evaluation modes.\n"
                        "Ranked against the RobustBench leaderboard."
                    },
                }
            }
        ]
    }
    project = _map_projects(doc)[0]
    assert project.url == "github.com/jordanreyes/meshpad"
    assert project.bullets == [
        "Open-source Python package with two evaluation modes.",
        "Ranked against the RobustBench leaderboard.",
    ]


def test_a_link_inside_a_real_bullet_is_left_alone():
    """Only a bullet that is NOTHING but a link goes. A sentence that happens
    to cite a link is the user's own content."""
    from app.parsing.mapper import _is_only_a_link

    assert _is_only_a_link("(github.com/jordan/visprobe)")
    assert _is_only_a_link("https://cvlinter.com")
    assert _is_only_a_link("  github.com/x/y.  ")
    assert not _is_only_a_link("Shipped it at github.com/jordan/visprobe last year")
    assert not _is_only_a_link("Built with Node.js and Next.js")
    assert not _is_only_a_link("Open-source Python package (pip install visprobe)")


_PROJECTS_RAW = (
    "Projects VisProbe github.com/jordanreyes/meshpad "
    "• Open-source Python package with two evaluation modes. "
    "CVLinter cv-linter.vercel.app "
    "• Built a CV linter for software engineers. "
    "Education Northeastern University London"
)


def _projects_doc():
    return {
        "data": {
            "rawText": _PROJECTS_RAW,
            "project": [
                {
                    "parsed": {
                        "projectTitle": {"raw": "VisProbe"},
                        "projectDescription": {
                            "raw": "• Open-source Python package with two "
                            "evaluation modes."
                        },
                    }
                },
                {
                    "parsed": {
                        "projectTitle": {"raw": "CVLinter"},
                        "projectDescription": {
                            "raw": "• Built a CV linter for software engineers."
                        },
                    }
                },
            ],
        }
    }


def test_project_links_are_recovered_from_the_raw_text():
    """Affinda returns a project's link in neither projectTitle nor
    projectDescription: 51 of 53 corpus entries came back with no link while
    the text sat in the extraction next to the name. Dropping it means the
    exported CV loses the reader's only way to see the work. Live 2026-09-02."""
    from app.parsing.mapper import map_resume

    projects = map_resume(_projects_doc()).projects
    assert [p.url for p in projects] == [
        "github.com/jordanreyes/meshpad",
        # a bare domain, which URL_PATTERN refuses outside this context
        "cv-linter.vercel.app",
    ]


def test_no_link_is_invented_for_a_project_that_has_none():
    from app.parsing.mapper import map_resume

    doc = _projects_doc()
    doc["data"]["rawText"] = (
        "Projects VisProbe • Open-source Python package. "
        "CVLinter • Built a CV linter. Education Northeastern"
    )
    assert [p.url for p in map_resume(doc).projects] == [None, None]


def test_a_link_is_not_borrowed_from_a_neighbouring_project():
    """The window stops at the first bullet, so the second project cannot
    inherit the first one's link."""
    from app.parsing.mapper import map_resume

    doc = _projects_doc()
    doc["data"]["rawText"] = (
        "Projects VisProbe github.com/jordan/visprobe "
        "• Open-source Python package. CVLinter • Built a CV linter. "
        "Education Northeastern"
    )
    urls = [p.url for p in map_resume(doc).projects]
    assert urls == ["github.com/jordan/visprobe", None]


_MERGED_RAW = (
    "PROJECTS VisProbe (github.com/jordanreyes/meshpad) "
    "Open-source Python package with two evaluation modes. "
    "CVLinter (https://cvlinter.com) Built and deployed a CV linter for "
    "software engineers. EDUCATION Northeastern University London"
)


def _merged_doc():
    """What the parser returned live on 2026-09-02: one entry, both projects."""
    return {
        "data": {
            "rawText": _MERGED_RAW,
            "project": [
                {
                    "parsed": {
                        "projectTitle": {"raw": "VisProbe"},
                        "projectDescription": {
                            "raw": "(github.com/jordanreyes/meshpad)\n"
                            "Open-source Python package with two evaluation "
                            "modes.\n"
                            "Built and deployed a CV linter for software "
                            "engineers."
                        },
                    }
                }
            ],
        }
    }


def test_a_merged_projects_section_is_resegmented_from_the_cv_text():
    """The parser lost the second project's heading and filed its work under
    the first. When the CV's own text lists more projects than the parser
    returned, re-segment from the text."""
    from app.parsing.mapper import map_resume

    projects = map_resume(_merged_doc()).projects
    assert [p.name for p in projects] == ["VisProbe", "CVLinter"]
    assert [p.url for p in projects] == [
        "github.com/jordanreyes/meshpad",
        "https://cvlinter.com",
    ]
    assert projects[0].description.startswith("Open-source Python package")
    assert projects[1].description.startswith("Built and deployed")


def test_the_repair_still_reports_that_the_cv_runs_them_together():
    """Repairing the parse must not hide the problem: any other ATS reads the
    file, not our repair, and will merge them the same way."""
    from app.checks.parse_signals import detect_signals
    from app.parsing.mapper import map_resume

    doc = _merged_doc()
    parsed = map_resume(doc)
    merged = [f for f in detect_signals(doc, parsed) if f.rule == "projects-merged"]
    assert len(merged) == 1
    assert merged[0].severity == "error"


def test_a_correctly_parsed_projects_section_is_left_alone():
    """Zero of the 24 corpus CVs with projects trip the re-split. The parser's
    own structure wins whenever it is not demonstrably short."""
    from app.parsing.mapper import map_resume

    doc = _merged_doc()
    doc["data"]["project"].append(
        {
            "parsed": {
                "projectTitle": {"raw": "CVLinter"},
                "projectDescription": {"raw": "Built and deployed a CV linter."},
            }
        }
    )
    projects = map_resume(doc).projects
    assert [p.name for p in projects] == ["VisProbe", "CVLinter"]
    # the second entry keeps the parser's own description, not a raw-text slice
    assert projects[1].description == "Built and deployed a CV linter."


def _edu_doc(raw_line, parsed, dates_raw=None):
    entry = dict(parsed)
    if dates_raw:
        entry["educationDates"] = {"raw": dates_raw, "parsed": None}
    return {"data": {"education": [{"raw": raw_line, "parsed": entry}]}}


def test_education_keeps_the_candidates_own_words():
    """Gluing Affinda's degree and major fragments back together reworded 46
    of 80 corpus entries. One CV's "MS in AI and Computer Science | Distinction"
    exported as "MS in Computer Science, AI" with the distinction gone."""
    from app.parsing.mapper import map_resume

    doc = _edu_doc(
        "Northeastern University London – MS in AI and Computer Science | "
        "Distinction September 2025",
        {
            "educationOrganization": {"raw": "Northeastern University London"},
            "educationAccreditation": {"raw": "MS in"},
            "educationMajor": [{"raw": "Computer Science"}, {"raw": "AI"}],
        },
        dates_raw="September 2025",
    )
    edu = map_resume(doc).education[0]
    assert edu.line == (
        "Northeastern University London – MS in AI and Computer Science | Distinction"
    )


def test_education_line_stops_at_detail_bullets_and_skips_coursework_runs():
    from app.parsing.mapper import map_resume

    doc = _edu_doc(
        "Bilkent University B.S. in Physics Ankara, Turkey ◦ GPA: 3.76/4.00",
        {"educationOrganization": {"raw": "Bilkent University"}},
    )
    assert map_resume(doc).education[0].line == (
        "Bilkent University B.S. in Physics Ankara, Turkey"
    )

    courses = ", ".join(f"Course {i} on a long topic name" for i in range(12))
    doc = _edu_doc(
        f"UC Berkeley Applied Math {courses}",
        {"educationOrganization": {"raw": "UC Berkeley"}},
    )
    # longer than any real entry: a coursework list came along, so fall back
    assert map_resume(doc).education[0].line is None


def test_an_education_entry_with_no_school_or_dates_is_a_fragment():
    from app.models import Education

    assert Education(degree="Master of Science").is_fragment()
    assert not Education(institution="MIT").is_fragment()
    assert not Education(degree="BSc", end_date="2019-06").is_fragment()


def test_pay_inputs_come_from_affindas_totals_and_geocoded_location():
    p = map_resume(
        {
            "data": {
                "totalYearsExperience": {"parsed": 6.4},
                "location": {
                    "raw": "London, UK",
                    "parsed": {"city": "London", "countryCode": "gb"},
                },
            }
        }
    )

    assert p.pay_inputs.years_experience == 6.4
    assert p.pay_inputs.country_code == "GB"
    assert p.pay_inputs.city == "London"


def test_a_us_cv_gets_its_state_for_the_pay_check():
    def state(location: dict) -> str | None:
        return map_resume({"data": {"location": location}}).pay_inputs.us_state

    assert state({"raw": "Austin, TX", "parsed": {"countryCode": "US"}}) == "TX"
    # the parser's own state field, as a code or a name
    assert state({"parsed": {"countryCode": "US", "state": "WA"}}) == "WA"
    assert state({"parsed": {"countryCode": "US", "state": "Oregon"}}) == "OR"
    # "Washington, DC" is the capital, not the state
    assert state({"raw": "Washington, DC", "parsed": {"countryCode": "US"}}) == "DC"
    # no state outside the US, and none guessed when the CV gives none
    assert state({"raw": "Perth, WA", "parsed": {"countryCode": "AU"}}) is None
    assert state({"raw": "Remote, US", "parsed": {"countryCode": "US"}}) is None


def test_pay_inputs_stay_empty_when_the_cv_doesnt_say():
    """Nothing is guessed: the user fills in what the CV leaves out."""
    p = map_resume(
        {"data": {"totalYearsExperience": "lots", "location": {"raw": "Remote"}}}
    )

    assert p.pay_inputs.years_experience is None
    assert p.pay_inputs.country_code is None
    assert p.pay_inputs.city is None


def test_the_name_is_read_as_written():
    """Affinda split a name into parts at a loose accent, so the letter
    repair couldn't reach it; the name as written could (2026-12-28)."""
    doc = {
        "data": {
            "candidateName": {
                "raw": "Ana Lima",
                "parsed": {"firstName": {"raw": "An"}, "familyName": {"raw": "a Lima"}},
            }
        }
    }
    assert map_resume(doc).contact.name == "Ana Lima"
    # no raw text: the parts, as before
    doc["data"]["candidateName"] = {
        "parsed": {"firstName": "Ana", "familyName": "Lima"}
    }
    assert map_resume(doc).contact.name == "Ana Lima"

"""Mapping Affinda's document JSON into our ParseResponse shape."""

from app.services.mapper import map_resume


def test_maps_real_fixture(sample_doc):
    p = map_resume(sample_doc)

    assert p.contact.name == "Jordan Reyes"
    assert p.contact.email == "jordan.reyes@example.com"
    assert len(p.contact.websites) == 2
    assert (p.summary or "").startswith("Senior Full-Stack Engineer")

    assert len(p.work_experience) == 4
    job = p.work_experience[0]
    assert (job.employer, job.title) == ("Chess.com", "Senior Frontend Engineer")
    assert job.end_date == "Present"
    assert len(job.bullets) == 5

    # majors arrive as mangled fragments; mapping cleans the punctuation
    assert p.education[1].field_of_study == "Engineering, Computer"

    # single-bullet project descriptions lose their "• " prefix
    assert p.projects[0].description.startswith("Open-source")

    # skills are deduplicated for display
    assert len(p.skills_flat) == len({s.lower() for s in p.skills_flat})

    assert p.raw == sample_doc


def test_original_sections_align_with_entries(sample_doc):
    p = map_resume(sample_doc)
    titles = [s.title for s in p.original_sections]
    assert titles == [
        "Contact",
        "Summary",
        "Experience",
        "Education",
        "Projects",
        "Skills",
    ]
    experience = p.original_sections[2]
    assert len(experience.blocks) == len(p.work_experience)
    assert p.original_sections[5].blocks[0].startswith("Languages: TypeScript")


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
    assert p.original_sections == []


def test_project_url_drops_the_punctuation_wrapped_around_it():
    """CVs write links in brackets or at the end of a sentence. Keeping the
    bracket exports a broken href and renders a stray one."""
    from app.services.mapper import _url_in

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
    from app.services.mapper import _label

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
    from app.services.mapper import map_resume

    parsed = map_resume(sample_doc)
    for job in parsed.work_experience:
        for field in (job.title, job.employer):
            assert field is None or field == field.strip(" ,;:·|–—-")
    for edu in parsed.education:
        for field in (edu.institution, edu.degree):
            assert field is None or field == field.strip(" ,;:·|–—-")

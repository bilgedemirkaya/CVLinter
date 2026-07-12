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

"""The "not a software CV" warning, on made-up CVs from other fields and
from software. Every person here is invented."""

import pytest

from app.checks.field import looks_like_software_cv
from app.models import ContactInfo, Education, ParseResponse, WorkExperience


def cv(
    titles: list[str] = (),  # type: ignore[assignment]
    skills: list[str] = (),  # type: ignore[assignment]
    degree: str | None = None,
    summary: str | None = None,
) -> ParseResponse:
    return ParseResponse(
        contact=ContactInfo(),
        summary=summary,
        work_experience=[
            WorkExperience(title=t, bullets=["Did the work."]) for t in titles
        ],
        education=[Education(line=degree)] if degree else [],
        skills_flat=list(skills),
    )


OTHER_FIELDS = {
    "nurse": cv(
        ["Senior Staff Nurse", "Staff Nurse"],
        ["Patient care", "Wound care", "Medication administration", "Excel"],
        "BSc Nursing",
        "Registered nurse with eight years on acute medical wards.",
    ),
    "accountant": cv(
        ["Senior Accountant", "Accounts Assistant"],
        ["IFRS", "Excel", "SAP", "Month-end close", "SQL"],
        "BA Accounting and Finance",
    ),
    "teacher": cv(
        ["Mathematics Teacher", "Teaching Assistant"],
        ["Lesson planning", "Classroom management", "Google Classroom"],
        "PGCE Secondary Mathematics",
    ),
    # "engineer" alone isn't software
    "mechanical engineer": cv(
        ["Mechanical Engineer", "Graduate Design Engineer"],
        ["SolidWorks", "AutoCAD", "FEA", "MATLAB (Programming Language)"],
        "MEng Mechanical Engineering",
    ),
    # a few web skills don't make a developer
    "marketer": cv(
        ["Marketing Manager", "Digital Marketing Executive"],
        ["SEO", "Google Analytics", "HTML", "CSS", "Mailchimp"],
        "BA Marketing",
    ),
}

SOFTWARE = {
    "developer": cv(["Senior Software Engineer", "Web Developer"], ["React"]),
    "backend title only": cv(["Backend Engineer"]),
    "new grad with a degree and projects": cv(
        degree="BSc Computer Science", skills=["Python", "Git"]
    ),
    "data scientist": cv(["Data Scientist"], ["Python", "pandas", "SQL"]),
    "career changer, skills only": cv(
        ["Retail Supervisor"], ["JavaScript", "TypeScript", "React", "Node.js"]
    ),
    # Affinda's skill names carry a label in brackets
    "skills as Affinda names them": cv(
        ["Consultant"],
        [
            "Python (Programming Language)",
            "Pandas (Python Package)",
            "React.js (Javascript Library)",
            "Git (Version Control System)",
        ],
    ),
    "summary names the work": cv(
        ["Freelance"], summary="Full-stack developer building SaaS products."
    ),
}


@pytest.mark.parametrize("name", OTHER_FIELDS)
def test_other_fields_get_the_warning(name: str) -> None:
    assert looks_like_software_cv(OTHER_FIELDS[name]) is False


@pytest.mark.parametrize("name", SOFTWARE)
def test_software_cvs_dont(name: str) -> None:
    assert looks_like_software_cv(SOFTWARE[name]) is True


def test_nothing_read_makes_no_claim() -> None:
    # an empty parse is a reading problem, not a field one
    assert looks_like_software_cv(cv()) is True

"""ATS-safe export (Phase 4b): one template, the user's words only, real
selectable text an ATS can read back out."""

import io

from pypdf import PdfReader

from app.models import ApprovedFix, ParseResponse
from app.services.export_pdf import render_pdf


def _cv(raw=None):
    return ParseResponse(
        contact={
            "name": "Jordan Reyes",
            "email": "b@example.com",
            "phone": "+44 1234",
            "location": "London, UK",
            "websites": ["github.com/jordan"],
        },
        summary="Senior engineer with 5+ years at consumer scale.",
        work_experience=[
            {
                "employer": "Chess.com",
                "title": "Senior Frontend Engineer",
                "start_date": "2021-11-30",
                "end_date": "Present",
                "bullets": ["Built a CI/CD pipeline deploying 8 QA environments"],
            }
        ],
        education=[
            {
                "institution": "Northeastern University",
                "degree": "MSc",
                "field_of_study": "Computer Science",
                "end_date": "2025-01",
            }
        ],
        projects=[
            {
                "name": "VisProbe",
                "url": "github.com/jordan/visprobe",
                "description": "Open-source robustness evaluation package",
            }
        ],
        skills_flat=["Python", "Clinker"],  # Clinker = a parser invention
        raw=raw or {},
    )


def _text(pdf_bytes: bytes) -> str:
    assert pdf_bytes.startswith(b"%PDF"), "not a PDF"
    reader = PdfReader(io.BytesIO(pdf_bytes))
    return "\n".join(page.extract_text() for page in reader.pages)


def test_export_renders_selectable_text():
    text = _text(render_pdf(_cv(), []))
    assert "Jordan Reyes" in text
    assert "EXPERIENCE" in text  # our own heading convention, ATS-parseable
    assert "Built a CI/CD pipeline deploying 8 QA environments" in text
    assert "Northeastern University" in text
    assert "VisProbe" in text


def test_dates_render_human_readable():
    text = _text(render_pdf(_cv(), []))
    assert "Nov 2021 – Present" in text


def test_approved_fixes_are_applied():
    fixes = [
        ApprovedFix(
            original="Built a CI/CD pipeline deploying 8 QA environments",
            revised="Built a CI/CD pipeline deploying 8 QA environments, saving 5 min per deploy",
        )
    ]
    text = _text(render_pdf(_cv(), fixes))
    assert "saving 5 min per deploy" in text


def test_unmatched_fix_is_ignored():
    fixes = [ApprovedFix(original="not a real bullet", revised="should not appear")]
    text = _text(render_pdf(_cv(), fixes))
    assert "should not appear" not in text


def test_skills_come_from_raw_text_never_normalized():
    """The user's own skills section renders; parser inventions never do."""
    raw = {
        "data": {
            "rawText": "EXPERIENCE\nChess.com\nTECHNICAL SKILLS\n"
            "Languages: Python, TypeScript\nFrontend: Tailwind"
        }
    }
    text = _text(render_pdf(_cv(raw=raw), []))
    assert "Tailwind" in text
    assert "Clinker" not in text


def test_skills_categories_split_into_lines():
    """Line breaks between categories are load-bearing: rendered inline, a
    parser reads '…CSS, Tailwind Backend: FastAPI…' as a term called
    'Tailwind Backend' (verified against the live engine)."""
    from app.services.export_pdf import _split_before_labels

    lines = _split_before_labels(
        "Languages: Python, C++ Frontend: Vue, Tailwind ML & Data: PyTorch"
    )
    assert lines == [
        "Languages: Python, C++",
        "Frontend: Vue, Tailwind",
        "ML & Data: PyTorch",
    ]


def test_skills_omitted_without_a_skills_section():
    """Affinda's flat skill list is inferred from prose anywhere in the CV,
    not scraped from a section the candidate wrote (confirmed live: a CV
    with no skills heading at all still produced a hundred-plus "skills"
    from job titles and generic nouns). Rendering that list as a "Skills"
    section would fabricate a section the export can never invent."""
    text = _text(render_pdf(_cv(), []))
    assert "SKILLS" not in text
    assert "Python" not in text


def test_unicode_names_survive():
    cv = _cv()
    cv.contact.name = "Deniz Çelik"
    text = _text(render_pdf(cv, []))
    assert "Deniz" in text and "elik" in text


# --- endpoint ---------------------------------------------------------------


def test_endpoint_returns_pdf_attachment(client):
    r = client.post("/export", json={"cv": _cv().model_dump(), "fixes": []})
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert "attachment" in r.headers["content-disposition"]
    assert r.content.startswith(b"%PDF")


def test_endpoint_rejects_empty_cv(client):
    empty = ParseResponse(contact={})
    r = client.post("/export", json={"cv": empty.model_dump(), "fixes": []})
    assert r.status_code == 422

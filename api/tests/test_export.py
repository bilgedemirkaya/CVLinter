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


def test_dense_cv_still_fits_one_page():
    """One page is part of the template: when content overflows, the fit
    ladder steps the whole sheet down (type, then margins) until it fits."""
    cv = _cv()
    bullet = (
        "Delivered a measurable improvement to the platform by rebuilding the "
        "ingestion pipeline end to end and cutting latency for every "
        "downstream consumer of the service"
    )
    job = cv.work_experience[0]
    job.bullets = [f"{bullet}, iteration {i}" for i in range(6)]
    cv.work_experience = [job.model_copy(deep=True) for _ in range(4)]

    pdf = render_pdf(cv, [])
    reader = PdfReader(io.BytesIO(pdf))
    assert len(reader.pages) == 1


def test_unicode_names_survive():
    cv = _cv()
    cv.contact.name = "Deniz Çelik"
    text = _text(render_pdf(cv, []))
    assert "Deniz" in text and "elik" in text


# --- preview ----------------------------------------------------------------


def test_preview_is_the_same_document_with_fixes_marked():
    from app.services.export_pdf import render_preview

    fixes = [
        ApprovedFix(
            original="Built a CI/CD pipeline deploying 8 QA environments",
            revised="Built a CI/CD pipeline deploying 8 QA environments, saving 5 min per deploy",
        )
    ]
    preview = render_preview(_cv(), fixes)
    assert "saving 5 min per deploy" in preview.html
    # the revised bullet is washed; only the CSS mentions the class otherwise
    assert 'class="fixed-mark"' in preview.html
    assert "Northeastern University" in preview.html
    assert "<script" not in preview.html.lower()
    assert preview.pages == 1
    assert preview.target_pages == 1


def test_preview_escapes_cv_content():
    from app.services.export_pdf import render_preview

    cv = _cv()
    cv.contact.name = "<img src=x onerror=alert(1)> Doe"
    html = render_preview(cv, []).html
    assert "<img" not in html
    assert "&lt;img" in html


def test_preview_lines_carry_their_source_for_inline_editing():
    """Every editable line carries the pre-fix original apply_fixes keys on,
    so a manual edit of an already-revised line replaces its fix instead of
    stacking a second one. The PDF path carries no editing handles."""
    from app.services.export_pdf import _document, render_preview

    fixes = [
        ApprovedFix(
            original="Built a CI/CD pipeline deploying 8 QA environments",
            revised="Built a CI/CD pipeline deploying 8 QA environments, saving 5 min per deploy",
        )
    ]
    html = render_preview(_cv(), fixes).html
    # the revised bullet points back at its original
    assert 'data-source="Built a CI/CD pipeline deploying 8 QA environments"' in html
    assert 'data-where="Chess.com"' in html
    # untouched lines point at themselves
    assert 'data-source="Open-source robustness evaluation package"' in html
    assert 'data-where="VisProbe"' in html
    assert 'data-where="summary"' in html
    # the PDF document has none of this
    pdf_html, _ = _document(_cv(), frozenset())
    assert "data-source" not in pdf_html
    assert "sec-controls" not in pdf_html


def test_preview_endpoint_returns_document_and_page_facts(client):
    r = client.post("/export/preview", json={"cv": _cv().model_dump(), "fixes": []})
    assert r.status_code == 200
    body = r.json()
    assert "Jordan Reyes" in body["html"]
    assert body["pages"] == 1
    assert body["target_pages"] == 1
    assert body["sheet_width_px"] > 700  # true A4 width in CSS px
    assert body["page_content_px"] > 0


def test_two_page_source_is_not_crushed_to_one():
    """The fit target is the source CV's own page count: content that a
    2-page original produces stays at 2 pages and base type, instead of
    being shrunk toward the ladder floor."""
    cv = _cv()
    bullet = (
        "Delivered a measurable improvement to the platform by rebuilding the "
        "ingestion pipeline end to end and cutting latency for every "
        "downstream consumer of the service"
    )
    job = cv.work_experience[0]
    job.bullets = [f"{bullet}, iteration {i}" for i in range(6)]
    cv.work_experience = [job.model_copy(deep=True) for _ in range(4)]
    cv.raw = {"meta": {"pages": [{"pageIndex": 0}, {"pageIndex": 1}]}}

    pdf = render_pdf(cv, [])
    reader = PdfReader(io.BytesIO(pdf))
    assert len(reader.pages) == 2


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


def test_rendered_string_edits_apply_to_the_pdf():
    """Dates, entry headers, and section headings are edited as their
    rendered strings, overridden at render time in preview AND download."""
    fixes = [
        ApprovedFix(original="Nov 2021 – Present", revised="Nov 2021 – Dec 2024"),
        ApprovedFix(original="Senior Frontend Engineer", revised="Staff Engineer"),
        ApprovedFix(original="EXPERIENCE", revised="Work history"),
    ]
    text = _text(render_pdf(_cv(), fixes))
    assert "Nov 2021 – Dec 2024" in text
    assert "Nov 2021 – Present" not in text
    assert "Staff Engineer" in text
    # heading edits keep the template's uppercase
    assert "WORK HISTORY" in text
    assert "EXPERIENCE" not in text


def test_section_order_applies_and_never_loses_a_section():
    from app.services.export_pdf import render_preview

    preview = render_preview(
        _cv(), [], section_order=["education", "experience", "nonsense"]
    )
    assert preview.sections[:2] == ["education", "experience"]
    # unmentioned sections survive in classic order
    assert set(preview.sections) >= {"summary", "projects"}
    text = _text(render_pdf(_cv(), [], section_order=["education", "experience"]))
    assert text.index("EDUCATION") < text.index("EXPERIENCE")


def test_missing_contact_fields_can_be_added_via_fixes():
    """A missing phone shows as a preview-only add slot; a fix keyed on the
    sentinel supplies the value, which then renders in the contact line of
    both preview and PDF. Neither slot nor sentinel ever reaches the PDF."""
    from app.services.export_pdf import render_preview

    cv = _cv()
    cv.contact.phone = None
    html = render_preview(cv, []).html
    assert 'class="add-slot" data-source="__add-phone__"' in html

    fixes = [ApprovedFix(original="__add-phone__", revised="+31 6 1234 5678")]
    filled = render_preview(cv, fixes).html
    assert "+31 6 1234 5678" in filled

    text = _text(render_pdf(cv, fixes))
    assert "+31 6 1234 5678" in text
    assert "__add-phone__" not in text
    assert "+ phone" not in _text(render_pdf(cv, []))  # slot is preview-only


def test_name_edit_applies_everywhere():
    fixes = [ApprovedFix(original="Jordan Reyes", revised="J. Reyes")]
    text = _text(render_pdf(_cv(), fixes))
    assert "J. Reyes" in text
    assert "Jordan Reyes" not in text


def test_skills_lines_are_editable_and_overridable():
    """Skills category lines edit like any rendered string: the preview
    tags each line with its own text, and an override lands in the PDF
    with the label re-bolded from the edited line."""
    from app.services.export_pdf import render_preview

    raw = {
        "data": {
            "rawText": "EXPERIENCE\nChess.com\nTECHNICAL SKILLS\n"
            "Languages: Python, TypeScript\nFrontend: Tailwind"
        }
    }
    html = render_preview(_cv(raw=raw), []).html
    assert 'data-source="Languages: Python, TypeScript"' in html
    assert 'data-where="skills"' in html

    fixes = [
        ApprovedFix(
            original="Languages: Python, TypeScript",
            revised="Languages: Python, TypeScript, Rust",
        )
    ]
    text = _text(render_pdf(_cv(raw=raw), fixes))
    assert "Languages: Python, TypeScript, Rust" in text

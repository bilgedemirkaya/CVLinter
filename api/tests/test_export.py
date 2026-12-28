"""ATS-safe export (Phase 4b): one template, the user's words only, real
selectable text an ATS can read back out."""

import io

from pypdf import PdfReader

from app.export.edits import apply_bullet_order
from app.export.pdf import render_pdf
from app.models import ApprovedFix, ParseResponse, Project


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


def _fix(original: str, revised: str, where: str | None = None) -> ApprovedFix:
    """A fix located the way the web locates one: by the data-where the test
    CV's preview puts on the line it edits, unless the test names it."""
    import html
    import re

    from app.export.pdf import render_preview

    if where is None:
        page = render_preview(_cv(), []).html
        found = re.findall(r'data-source="([^"]*)" data-where="([^"]*)"', page)
        where = {html.unescape(src): html.unescape(w) for src, w in found}[original]
    return ApprovedFix(original=original, revised=revised, where=where)


def _text(pdf_bytes: bytes) -> str:
    assert pdf_bytes.startswith(b"%PDF"), "not a PDF"
    reader = PdfReader(io.BytesIO(pdf_bytes))
    return "\n".join(page.extract_text() for page in reader.pages)


def _document_for(cv, fixes):
    """The PDF's own HTML (no editing handles), for asserting on real links."""
    from app.checks.text_match import fix_map
    from app.export.document import document_html
    from app.export.edits import apply_fixes

    return document_html(apply_fixes(cv, fixes), frozenset(), overrides=fix_map(fixes))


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
        _fix(
            original="Built a CI/CD pipeline deploying 8 QA environments",
            revised="Built a CI/CD pipeline deploying 8 QA environments, saving 5 min per deploy",
        )
    ]
    text = _text(render_pdf(_cv(), fixes))
    assert "saving 5 min per deploy" in text


def test_unmatched_fix_is_ignored():
    fixes = [_fix("not a real bullet", "should not appear", "document")]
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
    from app.export.document import split_before_labels

    lines = split_before_labels(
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
    from app.export.pdf import render_preview

    fixes = [
        _fix(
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
    from app.export.pdf import render_preview

    cv = _cv()
    cv.contact.name = "<img src=x onerror=alert(1)> Doe"
    html = render_preview(cv, []).html
    assert "<img" not in html
    assert "&lt;img" in html


def test_preview_lines_carry_their_source_for_inline_editing():
    """Every editable line carries the pre-fix original apply_fixes keys on,
    so a manual edit of an already-revised line replaces its fix instead of
    stacking a second one. The PDF path carries no editing handles."""
    from app.export.document import document_html
    from app.export.pdf import render_preview

    fixes = [
        _fix(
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
    pdf_html, _ = document_html(_cv(), frozenset())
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
        _fix(original="Nov 2021 – Present", revised="Nov 2021 – Dec 2024"),
        _fix(original="Senior Frontend Engineer", revised="Staff Engineer"),
        _fix(original="EXPERIENCE", revised="Work history"),
    ]
    text = _text(render_pdf(_cv(), fixes))
    assert "Nov 2021 – Dec 2024" in text
    assert "Nov 2021 – Present" not in text
    assert "Staff Engineer" in text
    # heading edits keep the template's uppercase
    assert "WORK HISTORY" in text
    assert "EXPERIENCE" not in text


def test_section_order_applies_and_never_loses_a_section():
    from app.export.pdf import render_preview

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
    from app.export.pdf import render_preview

    cv = _cv()
    cv.contact.phone = None
    html = render_preview(cv, []).html
    assert 'class="add-slot" data-source="__add-phone__"' in html

    fixes = [_fix("__add-phone__", "+31 6 1234 5678", "contact")]
    filled = render_preview(cv, fixes).html
    assert "+31 6 1234 5678" in filled

    text = _text(render_pdf(cv, fixes))
    assert "+31 6 1234 5678" in text
    assert "__add-phone__" not in text
    assert "+ phone" not in _text(render_pdf(cv, []))  # slot is preview-only


def test_name_edit_applies_everywhere():
    fixes = [_fix(original="Jordan Reyes", revised="J. Reyes")]
    text = _text(render_pdf(_cv(), fixes))
    assert "J. Reyes" in text
    assert "Jordan Reyes" not in text


def test_skills_lines_are_editable_and_overridable():
    """Skills category lines edit like any rendered string: the preview
    tags each line with its own text, and an override lands in the PDF
    with the label re-bolded from the edited line."""
    from app.export.pdf import render_preview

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
        _fix(
            original="Languages: Python, TypeScript",
            revised="Languages: Python, TypeScript, Rust",
            where="skills",
        )
    ]
    text = _text(render_pdf(_cv(raw=raw), fixes))
    assert "Languages: Python, TypeScript, Rust" in text


def _deleted(original: str, where: str | None = None) -> ApprovedFix:
    """Clearing a line in the preview is a fix with nothing on the other
    side: an empty revision means remove this, not "keep the original"."""
    return _fix(original, "", where)


def test_deleting_a_bullet_removes_it():
    text = _text(
        render_pdf(
            _cv(), [_deleted("Built a CI/CD pipeline deploying 8 QA environments")]
        )
    )
    assert "CI/CD pipeline" not in text
    # the role it belonged to stays
    assert "Senior Frontend Engineer" in text


def test_deleting_the_summary_drops_the_section():
    from app.export.pdf import render_preview

    fixes = [_deleted("Senior engineer with 5+ years at consumer scale.")]
    text = _text(render_pdf(_cv(), fixes))
    assert "consumer scale" not in text
    assert "SUMMARY" not in text
    # and the move controls stop offering a section that isn't there
    assert "summary" not in render_preview(_cv(), fixes).sections


def test_deleting_a_heading_removes_its_whole_section():
    """A body with no heading extracts worse than no section at all, so
    clearing the heading is how you drop a section."""
    from app.export.pdf import render_preview

    fixes = [_deleted("EDUCATION")]
    text = _text(render_pdf(_cv(), fixes))
    assert "EDUCATION" not in text
    assert "Northeastern" not in text
    assert "education" not in render_preview(_cv(), fixes).sections
    # unrelated sections are untouched
    assert "EXPERIENCE" in text


def test_deleting_an_entry_head_and_its_bullets_drops_the_entry():
    fixes = [
        _deleted("Senior Frontend Engineer"),
        _deleted("Chess.com"),
        _deleted("Nov 2021 – Present"),
        _deleted("Built a CI/CD pipeline deploying 8 QA environments"),
    ]
    text = _text(render_pdf(_cv(), fixes))
    for gone in ("Senior Frontend Engineer", "Chess.com", "Nov 2021", "CI/CD"):
        assert gone not in text
    # nothing left under the heading, so the heading goes too
    assert "EXPERIENCE" not in text
    # no placeholder invented in place of what was deleted
    assert "Role" not in text


def test_deleting_one_side_of_an_entry_head_leaves_no_dangling_comma():
    text = _text(render_pdf(_cv(), [_deleted("Chess.com")]))
    assert "Senior Frontend Engineer" in text
    assert "Chess.com" not in text
    assert "Senior Frontend Engineer," not in text


def test_deleting_a_contact_field_removes_it_from_the_line():
    text = _text(render_pdf(_cv(), [_deleted("+44 1234")]))
    assert "+44 1234" not in text
    assert "b@example.com" in text  # the rest of the contact line survives


def test_deleting_the_name_offers_the_add_slot_again():
    from app.export.pdf import render_preview

    fixes = [_deleted("Jordan Reyes")]
    html = render_preview(_cv(), fixes).html
    assert "Jordan Reyes" not in html
    assert 'class="add-slot" data-source="__add-name__"' in html
    assert "Jordan Reyes" not in _text(render_pdf(_cv(), fixes))


def test_deleting_every_skills_line_drops_the_skills_section():
    from app.export.pdf import render_preview

    raw = {
        "data": {
            "rawText": "EXPERIENCE\nChess.com\nTECHNICAL SKILLS\n"
            "Languages: Python, TypeScript\nFrontend: Tailwind"
        }
    }
    fixes = [
        _deleted("Languages: Python, TypeScript", "skills"),
        _deleted("Frontend: Tailwind", "skills"),
    ]
    text = _text(render_pdf(_cv(raw=raw), fixes))
    assert "Python" not in text
    assert "SKILLS" not in text
    assert "skills" not in render_preview(_cv(raw=raw), fixes).sections


def test_a_deletion_carries_no_edit_handles_into_the_preview():
    """The wash and the data-source handles describe replacement text. An
    empty revision has none, and must not tag unrelated lines."""
    from app.export.pdf import render_preview

    html = render_preview(_cv(), [_deleted("+44 1234")]).html
    assert 'data-source=""' not in html


def test_project_link_is_editable_and_lands_in_the_pdf():
    """A project's link edits like any other field: plain text in the preview
    so the editor gets the click, a real anchor in the download."""
    from app.export.pdf import render_preview

    html = render_preview(_cv(), []).html
    assert 'data-source="github.com/jordan/visprobe"' in html
    assert 'data-where="VisProbe"' in html

    fixes = [
        _fix(
            original="github.com/jordan/visprobe", revised="github.com/jordan/visprobe2"
        )
    ]
    pdf_html, _ = _document_for(_cv(), fixes)
    assert 'href="https://github.com/jordan/visprobe2"' in pdf_html
    assert "visprobe2" in _text(render_pdf(_cv(), fixes))


def test_project_without_a_link_offers_an_add_slot():
    from app.export.pdf import render_preview

    cv = _cv()
    cv.projects[0].url = None
    html = render_preview(cv, []).html
    assert 'class="add-slot" data-source="__add-project-url-0__"' in html
    assert "+ link" in html
    # the prompt is preview-only and unparenthesised
    assert "(+ link)" not in html
    assert "+ link" not in _text(render_pdf(cv, []))

    fixes = [_fix("__add-project-url-0__", "github.com/jordan/new", "VisProbe")]
    pdf_html, _ = _document_for(cv, fixes)
    assert 'href="https://github.com/jordan/new"' in pdf_html
    assert "(" in render_preview(cv, fixes).html  # a real URL gets parentheses
    assert "github.com/jordan/new" in _text(render_pdf(cv, fixes))


def test_each_project_gets_its_own_link_slot():
    from app.export.pdf import render_preview

    cv = _cv()
    cv.projects[0].url = None
    cv.projects.append(Project(name="Second", description="Another project"))
    html = render_preview(cv, []).html
    assert "__add-project-url-0__" in html
    assert "__add-project-url-1__" in html


def test_deleting_a_project_link_removes_it():
    text = _text(render_pdf(_cv(), [_deleted("github.com/jordan/visprobe")]))
    assert "github.com/jordan/visprobe" not in text
    assert "VisProbe" in text  # the project itself survives
    assert "github.com/jordan" in text  # an unrelated contact link is untouched


def test_bold_markers_become_real_bold_in_both_renderings():
    """Bold travels as **markers** in the fix text, so it survives a plain
    string pipeline and lands as <strong> in the preview AND the PDF."""
    from app.export.pdf import render_preview

    fixes = [
        _fix(
            original="Built a CI/CD pipeline deploying 8 QA environments",
            revised="Built a **CI/CD pipeline** deploying 8 QA environments",
        )
    ]
    html = render_preview(_cv(), fixes).html
    assert '<strong class="bold">CI/CD pipeline</strong>' in html
    assert "**" not in html  # markers never reach the reader

    pdf_html, _ = _document_for(_cv(), fixes)
    assert '<strong class="bold">CI/CD pipeline</strong>' in pdf_html
    text = _text(render_pdf(_cv(), fixes))
    assert "Built a CI/CD pipeline deploying 8 QA environments" in text
    assert "**" not in text


def test_a_bolded_line_still_keys_on_its_pre_fix_original():
    """Bolding is an edit like any other, so the line keeps keying on the
    text the CV started with. Editing it again replaces that fix instead of
    stacking a second one."""
    from app.export.pdf import render_preview

    fixes = [_fix(original="Senior Frontend Engineer", revised="**Staff** Engineer")]
    html = render_preview(_cv(), fixes).html
    assert 'data-source="Senior Frontend Engineer"' in html
    assert '<strong class="bold">Staff</strong> Engineer' in html


def test_bold_markers_cannot_smuggle_markup():
    """The whole security argument: escaping runs before the markers are
    converted, so the only tag that can appear is the one we write."""
    from app.export.pdf import render_preview

    fixes = [
        _fix(
            original="Senior engineer with 5+ years at consumer scale.",
            revised="**<script>alert(1)</script>** and <b>plain</b>",
        )
    ]
    html = render_preview(_cv(), fixes).html
    assert "<script>" not in html
    assert "&lt;script&gt;" in html
    assert "<b>" not in html
    assert '<strong class="bold">&lt;script&gt;alert(1)&lt;/script&gt;</strong>' in html


def test_pdf_metadata_carries_no_markers():
    fixes = [_fix(original="Jordan Reyes", revised="**Jordan** Reyes")]
    pdf_html, _ = _document_for(_cv(), fixes)
    assert "<title>Jordan Reyes CV</title>" in pdf_html
    assert "content='Jordan Reyes'" in pdf_html


_SKILLS_RAW = {
    "data": {
        "rawText": "EXPERIENCE\nChess.com\nTECHNICAL SKILLS\n"
        "Languages: Python, TypeScript\nFrontend: Tailwind"
    }
}


def test_skills_section_offers_an_empty_row_to_add_one():
    from app.export.pdf import render_preview

    html = render_preview(_cv(raw=_SKILLS_RAW), []).html
    assert 'class="add-slot" data-source="__add-skills-0__"' in html
    assert "+ add a line" in html
    # the prompt is preview-only
    assert "add a line" not in _text(render_pdf(_cv(raw=_SKILLS_RAW), []))


def test_an_added_skills_row_renders_and_exports():
    from app.export.pdf import render_preview

    cv = _cv(raw=_SKILLS_RAW)
    fixes = [_fix("__add-skills-0__", "Testing: pytest, Vitest", "skills")]
    html = render_preview(cv, fixes).html
    # the label bolds like the CV's own rows do, so the text is split by the tag
    assert "<strong>Testing:</strong> pytest, Vitest" in html
    # and a fresh empty row appears after it
    assert 'data-source="__add-skills-1__"' in html

    text = _text(render_pdf(cv, fixes))
    assert "Testing: pytest, Vitest" in text
    assert "__add-skills" not in text


def test_added_skills_rows_keep_their_order_and_can_be_deleted():
    from app.export.pdf import render_preview

    cv = _cv(raw=_SKILLS_RAW)
    fixes = [
        _fix("__add-skills-0__", "Testing: pytest", "skills"),
        _fix("__add-skills-1__", "Cloud: Fly.io", "skills"),
    ]
    html = render_preview(cv, fixes).html
    assert html.index("<strong>Testing:</strong>") < html.index(
        "<strong>Cloud:</strong>"
    )
    assert 'data-source="__add-skills-2__"' in html

    # clearing one drops it, and its key stays spent
    dropped = render_preview(
        cv, [*fixes[:1], _deleted("__add-skills-1__", "skills")]
    ).html
    assert "Fly.io" not in dropped
    assert "<strong>Testing:</strong> pytest" in dropped
    assert 'data-source="__add-skills-2__"' in dropped


def test_explicit_bold_wins_over_the_inferred_category_label():
    from app.export.pdf import render_preview

    cv = _cv(raw=_SKILLS_RAW)
    fixes = [
        _fix(
            original="Languages: Python, TypeScript",
            revised="Languages: **Python**, TypeScript",
            where="skills",
        )
    ]
    html = render_preview(cv, fixes).html
    assert '<strong class="bold">Python</strong>' in html
    # the inferred label is not marked as the user's own bold
    assert "<strong>Languages:</strong>" not in html


def test_deleting_every_skills_row_removes_the_section_from_the_preview_too():
    """The preview and the download must agree on whether a section exists,
    so the empty add row cannot keep an emptied section alive."""
    from app.export.pdf import render_preview

    cv = _cv(raw=_SKILLS_RAW)
    fixes = [
        _deleted("Languages: Python, TypeScript", "skills"),
        _deleted("Frontend: Tailwind", "skills"),
    ]
    preview = render_preview(cv, fixes)
    assert "skills" not in preview.sections
    assert "add a line" not in preview.html


def test_the_skills_label_bold_is_not_marked_as_the_users_own():
    """The editor turns <strong class="bold"> back into markers when a line
    is reopened. The inferred category label must not carry that class, or
    editing a skills line would silently make the label an explicit fix."""
    from app.export.pdf import render_preview

    html = render_preview(_cv(raw=_SKILLS_RAW), []).html
    assert "<strong>Languages:</strong>" in html
    assert '<strong class="bold">Languages:</strong>' not in html


def test_a_title_the_user_ends_with_a_comma_does_not_get_a_second():
    """The mapper strips extraction's separators; this is the other half, for
    a comma the user types themselves. Asserted on the document, not the
    extracted text: pypdf reads the space after a comma as positioning and
    drops it."""
    fixes = [_fix(original="Senior Frontend Engineer", revised="Staff Engineer,")]
    pdf_html, _ = _document_for(_cv(), fixes)
    assert "Staff Engineer," in pdf_html
    assert ",," not in pdf_html
    assert ",," not in _text(render_pdf(_cv(), fixes))


def _two_roles(title_a, title_b, bullets_a, bullets_b):
    """A CV whose two roles deliberately share text."""
    return ParseResponse(
        contact={"name": "Jordan Reyes", "email": "b@example.com"},
        work_experience=[
            {"employer": "Akkio", "title": title_a, "bullets": bullets_a},
            {"employer": "Yesil Science Lab", "title": title_b, "bullets": bullets_b},
        ],
        raw={"data": {"rawText": "EXPERIENCE Software Engineer, Akkio"}},
    )


def test_editing_one_role_does_not_rewrite_another_with_the_same_title():
    """Two roles can carry the same title text. Fixes used to be keyed on the
    text alone, so editing "Software Engineer" at one employer silently
    changed it at the other. Live misfire 2026-09-02: Akkio and Yesil
    Science Lab both read "Software Engineer"."""
    cv = _two_roles(
        "Software Engineer", "Software Engineer", ["Led the team"], ["Built a tool"]
    )
    fixes = [
        ApprovedFix(
            where="Akkio", original="Software Engineer", revised="Staff Engineer"
        )
    ]

    text = _text(render_pdf(cv, fixes))
    assert "Staff Engineer" in text
    # the other role keeps its own title
    assert text.count("Software Engineer") == 1, text


def test_an_identical_bullet_under_two_roles_is_edited_independently():
    """Same collision, on bullets rather than titles."""
    shared = "Mentored engineers and ran the on-call rotation"
    cv = _two_roles("Engineer", "Engineer", [shared], [shared])
    fixes = [
        ApprovedFix(where="Akkio", original=shared, revised="Mentored 5 engineers")
    ]

    text = _text(render_pdf(cv, fixes))
    assert "Mentored 5 engineers" in text
    assert shared.replace(" ", "") in text.replace(" ", "").replace("\n", "")


def test_the_ladder_spends_spacing_before_type_size():
    """A reader notices smaller body text long before a smaller margin, so
    every spacing option at a size is tried before the size drops. A real
    CV was rendering at 9.5pt when 10pt fit; fixing the order kept 11 corpus
    CVs at a point size they were losing and pushed none onto an extra page.
    Asserted on the ladder itself: a content fixture would sit on a knife
    edge and rot the moment the template's density changed."""
    from itertools import pairwise

    from app.export.style import BASE_FONT_PT, FIT_LADDER

    sizes = [pt for pt, _, _, _ in FIT_LADDER]
    assert sizes[0] == BASE_FONT_PT, "the first attempt must be full size"
    assert sizes == sorted(sizes, reverse=True), "type size only ever shrinks"
    assert sizes.count(BASE_FONT_PT) > 1, (
        "full size must get more than one spacing attempt before shrinking"
    )
    # Every step is denser than the last. Measured on the absolute line box
    # (pt x leading), not the ratio: dropping to 9.5pt can carry slightly
    # more relative leading and still take less room on the page.
    for (pt_a, lh_a, vm_a, hm_a), (pt_b, lh_b, vm_b, hm_b) in pairwise(FIT_LADDER):
        assert pt_b * lh_b < pt_a * lh_a, f"line box grew at {pt_b}pt"
        assert vm_b <= vm_a and hm_b <= hm_a, f"margins grew at {pt_b}pt"


def test_education_prints_as_written_and_leaves_out_fragments():
    """The export prints the candidate's own education line, and leaves out
    text the parser lifted from elsewhere (8 of 80 corpus entries, including
    a "Master of Science" taken from a real CV's summary)."""
    cv = ParseResponse(
        contact={"name": "Jordan Reyes", "email": "b@example.com"},
        education=[
            {
                "institution": "Northeastern University London",
                "degree": "MS in",
                "field_of_study": "Computer Science, AI",
                "end_date": "2025-09",
                "line": "Northeastern University London – MS in AI and "
                "Computer Science | Distinction",
            },
            {"degree": "Master of Science", "line": "Master of Science"},
        ],
    )
    pdf_html, _ = _document_for(cv, [])
    assert "MS in AI and Computer Science | Distinction" in pdf_html
    assert "Computer Science, AI" not in pdf_html
    assert pdf_html.count("Master of Science") == 0


def test_an_education_fragment_gets_one_honest_finding():
    from app.checks.parse_signals import _education_signals

    cv = ParseResponse(
        contact={"name": "B"}, education=[{"degree": "Master of Science"}]
    )
    rules = [f.rule for f in _education_signals(cv)]
    # not "add dates" and "add a degree" advice about an entry nobody wrote
    assert rules == ["education-fragment"]


def _three_bullets():
    cv = _cv()
    cv.work_experience[0].bullets = [
        "Built a CI/CD pipeline deploying 8 QA environments",
        "Led a team of 5 on the real-time classroom",
        "Standardized TypeScript structures across the codebase",
    ]
    return cv


def test_bullet_order_moves_bullets_in_the_pdf():
    cv = _three_bullets()
    order = {"Chess.com": ["Standardized TypeScript structures across the codebase"]}

    text = _text(render_pdf(cv, [], bullet_order=order))

    assert text.index("Standardized TypeScript") < text.index("Built a CI/CD")
    assert text.index("Built a CI/CD") < text.index("Led a team")


def test_bullet_order_ignores_text_the_role_does_not_have():
    cv = _three_bullets()
    moved = apply_bullet_order(cv, {"Chess.com": ["Not a bullet here"]})
    assert moved.work_experience[0].bullets == cv.work_experience[0].bullets


def test_a_moved_bullet_keeps_its_edit():
    """Order is keyed on the original text, so an edited bullet still
    moves, and the edit still lands."""
    cv = _three_bullets()
    original = "Standardized TypeScript structures across the codebase"
    fix = ApprovedFix(
        where="Chess.com", original=original, revised="Unified TypeScript types"
    )

    text = _text(render_pdf(cv, [fix], bullet_order={"Chess.com": [original]}))

    assert "Unified TypeScript types" in text
    assert text.index("Unified TypeScript") < text.index("Built a CI/CD")

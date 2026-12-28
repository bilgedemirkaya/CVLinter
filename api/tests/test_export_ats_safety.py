"""The properties an ATS parser depends on, pinned so a template change
can't quietly break parseability.

These are the offline half of the verification story (scripts/audit_export.py
runs the same checks against any CV, and scripts/roundtrip_export.py sends an
export back through a real parser). Everything here is checkable from the
file, needs no network, and would be invisible in a visual review.
"""

import io
import unicodedata

from pypdf import PdfReader

from app.export.pdf import render_pdf
from app.parsing.mapper import map_resume

# A CV that renders "profile" as a single ﬁ glyph extracts as text no keyword
# search will match. Same for icon fonts, whose glyphs have no character at all.
LIGATURES = "ﬀﬁﬂﬃﬄﬅﬆ"


def _pdf(sample_doc):
    cv = map_resume(sample_doc)
    pdf = render_pdf(cv, [])
    reader = PdfReader(io.BytesIO(pdf))
    return cv, reader, "\n".join(p.extract_text() for p in reader.pages)


def test_text_is_real_text_not_a_picture(sample_doc):
    _, reader, text = _pdf(sample_doc)
    assert not reader.is_encrypted, "a locked PDF blocks extraction entirely"
    assert len(text.split()) > 50
    for page in reader.pages:
        resources = page.get("/Resources", {}) or {}
        for xobj in (resources.get("/XObject", {}) or {}).values():
            assert xobj.get_object().get("/Subtype") != "/Image"


def test_every_font_maps_back_to_characters(sample_doc):
    """Without a ToUnicode map, extraction can yield glyph ids instead of
    letters: the CV looks perfect and reads as gibberish."""
    _, reader, _ = _pdf(sample_doc)
    fonts = {}
    for page in reader.pages:
        for font in (
            (page.get("/Resources", {}) or {}).get("/Font", {}) or {}
        ).values():
            obj = font.get_object()
            fonts[str(obj.get("/BaseFont"))] = "/ToUnicode" in obj
    assert fonts, "no fonts found"
    assert all(fonts.values()), fonts


def test_no_glyphs_that_break_keyword_matching(sample_doc):
    _, _, text = _pdf(sample_doc)
    assert not [c for c in text if c in LIGATURES]
    assert not [c for c in text if unicodedata.category(c) == "Co"]
    assert "­" not in text  # soft hyphen, splits words mid-token


def test_nothing_the_parser_gave_us_is_dropped(sample_doc):
    """The export renders from the parse, so every field that went in has to
    come back out of the PDF."""
    cv, _, text = _pdf(sample_doc)
    flat = "".join(text.split()).replace(",", "")

    def present(value: str) -> bool:
        return "".join(value.split()).replace(",", "") in flat

    assert cv.contact.name and present(cv.contact.name)
    for job in cv.work_experience:
        if job.title:
            assert present(job.title), job.title
        if job.employer:
            assert present(job.employer), job.employer
        for bullet in job.bullets:
            assert present(bullet), bullet[:40]


def test_reading_order_follows_the_document(sample_doc):
    """An ATS reads the content stream, not the picture. If the stream order
    doesn't match the layout, extraction scrambles."""
    cv, _, text = _pdf(sample_doc)
    flat = " ".join(text.split())
    name = flat.find((cv.contact.name or "").split()[0])
    first_role = flat.find((cv.work_experience[0].title or "").split()[0])
    first_bullet = flat.find(" ".join(cv.work_experience[0].bullets[0].split())[:30])
    assert -1 < name < first_role < first_bullet


def test_each_role_keeps_its_dates_on_one_line(sample_doc):
    """The entry head is the one place the template puts two things on a line
    (role left, dates right). They must extract together or an ATS can't tell
    which dates belong to which role."""
    cv, _, text = _pdf(sample_doc)
    for job in cv.work_experience:
        if not (job.title and job.start_date):
            continue
        head = job.title.split()[0]
        line = next((ln for ln in text.splitlines() if head in ln), "")
        assert any(ch.isdigit() for ch in line), f"{job.title}: {line!r}"


def test_no_placeholder_or_internal_text_reaches_the_reader(sample_doc):
    """Template scaffolding that leaks into the PDF is worse than a bug: the
    user sends it to an employer. Whether the export parses BETTER than the
    upload needs a real parser, which is scripts/roundtrip_export.py."""
    _, _, text = _pdf(sample_doc)
    assert "None" not in text, "a missing field rendered as the string None"
    assert "__add-" not in text, "an internal sentinel reached the document"
    assert "+ add" not in text, "a preview-only add slot reached the document"


def test_every_bullet_comes_back_whole(sample_doc):
    """Our own download must never trip the misread-bullets check: read
    back from the file, each bullet is one whole bullet line."""
    from app.parsing.bullets import file_bullet_lines

    cv = map_resume(sample_doc)
    lines = file_bullet_lines(render_pdf(cv, []), ".pdf")
    written = [b for job in cv.work_experience for b in job.bullets] + [
        b for project in cv.projects for b in project.bullets
    ]

    def norm(text: str) -> str:
        return " ".join(text.split())

    assert [norm(line) for line in lines] == [norm(b) for b in written]

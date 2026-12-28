"""ATS-safe export (Phase 4b): render the CV into the one classical template.

Not a resume builder — there is exactly ONE template, forever (locked in
docs/history.md 4b): single column, embedded real text, uppercase section headings
an ATS can't miss. The point is a copy of the CV that parses cleanly, not a
design product. The layout is HTML/CSS rendered by WeasyPrint; the CSS
below IS the template.

Authenticity by construction:

- Content comes only from the parsed CV plus the user's approved fixes.
- The skills section renders the RAW text of the CV's own skills section —
  never Affinda's normalized list, which can contain parser inventions
  ("CVLinter" → "Clinker"). No skills heading in the source CV means no
  skills section in the export; fabricating one from inferred keywords is
  exactly what this tool exists to catch.
- Nothing is stored: the PDF and preview are built in memory and streamed.
"""

from collections.abc import Mapping, Sequence
from typing import Any

from pydantic import BaseModel
from weasyprint import CSS, HTML
from weasyprint.text.fonts import FontConfiguration

from app.checks.text_match import (
    fix_map,
)
from app.export.document import document_html
from app.export.edits import apply_bullet_order, apply_fixes
from app.export.style import (
    A4_HEIGHT_MM,
    A4_WIDTH_MM,
    FIT_LADDER,
    MM_TO_PX,
    preview_css,
    template_css,
)
from app.models import (
    ApprovedFix,
    ParseResponse,
)


def _source_pages(cv: ParseResponse) -> int:
    """The uploaded CV's own page count (Affinda meta), the fit target. A
    1-page CV must export as 1 page; a 2-page source is allowed 2."""
    pages = (cv.raw.get("meta") or {}).get("pages") if cv.raw else None
    return max(1, len(pages)) if isinstance(pages, list) and pages else 1


def _choose_fit(
    html: HTML, font_config: FontConfiguration, target_pages: int
) -> tuple[Any, tuple[float, float, int, int]]:
    """Walk the ladder until the document fits the target page count; the
    last step wins even when it doesn't fit (content is never dropped)."""
    for step in FIT_LADDER:
        css = CSS(string=template_css(*step), font_config=font_config)
        document = html.render(stylesheets=[css], font_config=font_config)
        if len(document.pages) <= target_pages:
            break
    return document, step


def render_pdf(
    parsed: ParseResponse,
    fixes: list[ApprovedFix],
    section_order: Sequence[str] = (),
    bullet_order: Mapping[str, list[str]] | None = None,
) -> bytes:
    """The ATS-safe copy: user's content, one classical layout, real text,
    matching the source CV's page count whenever the ladder can."""
    cv = apply_fixes(apply_bullet_order(parsed, bullet_order or {}), fixes)
    overrides = fix_map(fixes)
    doc_html, _ = document_html(
        cv, frozenset(), overrides=overrides, order=section_order
    )
    html = HTML(string=doc_html)
    font_config = FontConfiguration()
    document, _ = _choose_fit(html, font_config, _source_pages(cv))
    return bytes(document.write_pdf())


class PreviewRender(BaseModel):
    """What the report's preview pane needs: the document at the exact fit
    step the PDF would use, plus the geometry to draw true page edges and
    the rendered section order for the move controls."""

    html: str
    pages: int
    target_pages: int
    sections: list[str]
    sheet_width_px: float
    vmargin_px: float
    page_content_px: float


def render_preview(
    parsed: ParseResponse,
    fixes: list[ApprovedFix],
    section_order: Sequence[str] = (),
    bullet_order: Mapping[str, list[str]] | None = None,
) -> PreviewRender:
    """The same document the PDF is built from, laid out with the same fit
    step the download would get, so the preview's page edges are honest.
    Editable lines carry their pre-fix original (what apply_fixes keys on),
    so an inline edit of an already-revised line replaces its fix instead
    of stacking a second one."""
    cv = apply_fixes(apply_bullet_order(parsed, bullet_order or {}), fixes)
    # the wash and the edit handles describe replacement text; a deletion has
    # none, so it only travels in overrides (where "" means "render nothing")
    marks = frozenset(f.revised for f in fixes if f.revised)
    sources = {f.revised: f.original for f in fixes if f.revised}
    overrides = fix_map(fixes)
    target = _source_pages(cv)
    fit_html, _ = document_html(cv, marks, overrides=overrides, order=section_order)
    font_config = FontConfiguration()
    document, step = _choose_fit(HTML(string=fit_html), font_config, target)
    font_pt, line_height, vmargin_mm, hmargin_mm = step
    html, rendered_sections = document_html(
        cv,
        marks,
        css=preview_css(font_pt, line_height, vmargin_mm, hmargin_mm),
        sources=sources,
        overrides=overrides,
        order=section_order,
    )
    return PreviewRender(
        html=html,
        pages=len(document.pages),
        target_pages=target,
        sections=rendered_sections,
        sheet_width_px=round(A4_WIDTH_MM * MM_TO_PX, 2),
        vmargin_px=round(vmargin_mm * MM_TO_PX, 2),
        page_content_px=round((A4_HEIGHT_MM - 2 * vmargin_mm) * MM_TO_PX, 2),
    )

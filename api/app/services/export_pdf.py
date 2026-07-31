"""ATS-safe export (Phase 4b): render the CV into the one classical template.

Not a resume builder — there is exactly ONE template, forever (locked in
ROADMAP 4b): single column, embedded real text, uppercase section headings
an ATS can't miss. The point is a copy of the CV that parses cleanly, not a
design product.

Authenticity by construction:

- Content comes only from the parsed CV plus the user's approved fixes.
- The skills section renders the RAW text of the CV's own skills section —
  never Affinda's normalized list, which can contain parser inventions
  ("CVLinter" → "Clinker"). If the raw slice isn't found, we fall back to
  the flat list, the one place normalization can leak in (documented on
  /methodology).
- Nothing is stored: the PDF is built in memory and streamed back.
"""

import re
from pathlib import Path

from fpdf import FPDF

from app.models import ApprovedFix, ParseResponse
from app.services.content_lint import skills_section_text

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"

MARGIN_MM = 18
BODY_PT = 10
BODY_LEAD = 5.2  # mm line height at 10pt
NAME_PT = 17
HEADING_PT = 10.5
CONTACT_PT = 9.5
INK = (28, 26, 24)  # warm near-black, prints well
RULE_GRAY = (160, 155, 148)


def apply_fixes(parsed: ParseResponse, fixes: list[ApprovedFix]) -> ParseResponse:
    """A copy of the parse with approved revisions swapped in, matched on the
    exact original text. Unmatched fixes are ignored — they can only come
    from a stale client."""
    if not fixes:
        return parsed
    replacement = {f.original: f.revised for f in fixes}

    updated = parsed.model_copy(deep=True)
    for job in updated.work_experience:
        job.bullets = [replacement.get(b, b) for b in job.bullets]
    for project in updated.projects:
        project.bullets = [replacement.get(b, b) for b in project.bullets]
        if project.description:
            project.description = replacement.get(
                project.description, project.description
            )
    if updated.summary:
        updated.summary = replacement.get(updated.summary, updated.summary)
    return updated


def _display_url(url: str) -> str:
    """Contact-line URLs read as text: no protocol, no trailing slash."""
    return re.sub(r"^https?://(www\.)?", "", url).rstrip("/")


def _clean(value: str | None) -> str:
    """Collapse whitespace (parsed fields can carry the source layout's line
    breaks). Formatting only — never changes the user's words."""
    return " ".join(value.split()) if value else ""


_ISO_DATE = re.compile(r"^(\d{4})-(\d{2})(?:-\d{2})?$")
_MONTHS = [
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
]


def _fmt_date(value: str | None) -> str | None:
    """ISO-ish dates render as 'Nov 2021'; anything else stays verbatim."""
    if not value:
        return None
    m = _ISO_DATE.match(value.strip())
    if not m:
        return value
    year, month = int(m.group(1)), int(m.group(2))
    if not 1 <= month <= 12:
        return value
    return f"{_MONTHS[month - 1]} {year}"


def _date_range(start: str | None, end: str | None) -> str | None:
    start_text, end_text = _fmt_date(start), _fmt_date(end)
    if start_text and end_text:
        return f"{start_text} – {end_text}"
    # a single date renders alone — "? – Jan 2025" looks broken on a CV
    return start_text or end_text


class _TemplatePDF(FPDF):
    """The one template. Plain enough that changing it needs a conversation."""

    def __init__(self) -> None:
        super().__init__(format="A4")
        self.set_margins(MARGIN_MM, MARGIN_MM)
        self.set_auto_page_break(auto=True, margin=MARGIN_MM)
        self.add_font("body", "", FONT_DIR / "LiberationSans-Regular.ttf")
        self.add_font("body", "B", FONT_DIR / "LiberationSans-Bold.ttf")
        self.add_font("body", "I", FONT_DIR / "LiberationSans-Italic.ttf")
        self.set_text_color(*INK)
        self.add_page()

    @property
    def content_width(self) -> float:
        return self.w - self.l_margin - self.r_margin

    def heading(self, text: str) -> None:
        self.ln(5)
        self.set_font("body", "B", HEADING_PT)
        self.cell(0, 6, text.upper(), new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(*RULE_GRAY)
        y = self.get_y()
        self.line(self.l_margin, y, self.w - self.r_margin, y)
        self.ln(2)
        self.set_font("body", "", BODY_PT)

    def entry_header(self, left: str, right: str | None) -> None:
        """Bold entry title with the date range right-aligned on its first
        line. Wrapping titles advance the cursor past every wrapped line —
        the date never overlaps the next entry."""
        start_y = self.get_y()
        self.set_font("body", "B", BODY_PT)
        right_text = right or ""
        right_width = self.get_string_width(right_text) + 1 if right_text else 0
        self.multi_cell(self.content_width - right_width, BODY_LEAD, left, align="L")
        end_y = self.get_y()
        if right_text:
            self.set_font("body", "", BODY_PT)
            self.set_xy(self.w - self.r_margin - right_width, start_y)
            self.cell(right_width, BODY_LEAD, right_text, align="R")
        self.set_y(max(end_y, start_y + BODY_LEAD))
        self.set_x(self.l_margin)
        self.set_font("body", "", BODY_PT)

    def bullet(self, text: str) -> None:
        indent = 5.0
        self.set_x(self.l_margin)
        self.cell(indent, BODY_LEAD, "•")
        self.multi_cell(self.content_width - indent, BODY_LEAD, text, align="L")

    def paragraph(self, text: str) -> None:
        self.set_x(self.l_margin)
        self.multi_cell(self.content_width, BODY_LEAD, text, align="L")


def render_pdf(parsed: ParseResponse, fixes: list[ApprovedFix]) -> bytes:
    """The ATS-safe copy: user's content, one classical layout, real text."""
    cv = apply_fixes(parsed, fixes)
    pdf = _TemplatePDF()

    # name + contact line
    name = _clean(cv.contact.name)
    pdf.set_title(f"{name} CV" if name else "CV")
    if name:
        pdf.set_author(name)
    pdf.set_creator("Cvlinter")
    if name:
        pdf.set_font("body", "B", NAME_PT)
        pdf.cell(0, 8, name, new_x="LMARGIN", new_y="NEXT")
    contact_bits = [
        cv.contact.location,
        cv.contact.phone,
        cv.contact.email,
        *(_display_url(w) for w in cv.contact.websites),
    ]
    contact_line = "  ·  ".join(b for b in contact_bits if b)
    if contact_line:
        pdf.set_font("body", "", CONTACT_PT)
        pdf.multi_cell(pdf.content_width, 4.6, contact_line, align="L")
    pdf.ln(1)

    if cv.summary:
        pdf.heading("Summary")
        pdf.paragraph(_clean(cv.summary))

    if cv.work_experience:
        pdf.heading("Experience")
        for i, job in enumerate(cv.work_experience):
            if i > 0:
                pdf.ln(2)
            title_bits = [b for b in (_clean(job.title), _clean(job.employer)) if b]
            pdf.entry_header(
                ", ".join(title_bits) or "Role",
                _date_range(job.start_date, job.end_date),
            )
            for bullet in job.bullets:
                pdf.bullet(_clean(bullet))

    if cv.education:
        pdf.heading("Education")
        for i, edu in enumerate(cv.education):
            if i > 0:
                pdf.ln(1)
            left_bits = [
                _degree_line(_clean(edu.degree), _clean(edu.field_of_study)),
                _clean(edu.institution),
            ]
            pdf.entry_header(
                ", ".join(b for b in left_bits if b) or "Education",
                _date_range(edu.start_date, edu.end_date),
            )

    if cv.projects:
        pdf.heading("Projects")
        for i, project in enumerate(cv.projects):
            if i > 0:
                pdf.ln(2)
            left = _clean(project.name) or "Project"
            if project.url:
                left += f"  ({project.url})"
            pdf.entry_header(left, _date_range(project.start_date, project.end_date))
            if project.description:
                pdf.paragraph(_clean(project.description))
            for bullet in project.bullets:
                pdf.bullet(_clean(bullet))

    # Skills: the user's own skills-section text, never the normalized list
    # (which can contain parser inventions). Fallback documented above.
    skills_text = _own_skills_text(cv)
    if skills_text:
        pdf.heading("Skills")
        for line in skills_text:
            pdf.paragraph(line)

    return bytes(pdf.output())


# A category label: one capitalized word, optionally "& another", then a
# colon — "Frontend:", "ML & Data:". Spaces are deliberately excluded so a
# skill before the label ("…, C++ Frontend:") can never be swallowed.
_SKILL_LABEL = re.compile(r"\b[A-Z][A-Za-z+]*(?:\s*&\s*[A-Z][A-Za-z+]*)?:")


def _split_before_labels(reflowed: str) -> list[str]:
    """One line per category label; overlapping label matches (the "Data:"
    inside "ML & Data:") never create orphan fragments."""
    cuts: list[int] = []
    last_end = 0
    for m in _SKILL_LABEL.finditer(reflowed):
        if m.start() >= last_end:
            cuts.append(m.start())
            last_end = m.end()
    if not cuts:
        return [reflowed]
    lines = []
    if cuts[0] > 0:
        lines.append(reflowed[: cuts[0]].strip())
    for start, end in zip(cuts, [*cuts[1:], len(reflowed)], strict=True):
        lines.append(reflowed[start:end].strip())
    return [line for line in lines if line]


def _degree_line(degree: str, field: str) -> str:
    """ "MSc" + "CS" -> "MSc, CS"; "Master of Science in" + "CS" -> no comma."""
    if not degree:
        return field
    if not field:
        return degree
    joiner = " " if degree.rstrip().lower().endswith((" in", " of")) else ", "
    return f"{degree.rstrip()}{joiner}{field}"


def _own_skills_text(cv: ParseResponse) -> list[str]:
    slice_ = skills_section_text(cv.raw) if cv.raw else None
    if slice_:
        # Drop the heading itself (ALL-CAPS words at the start of the slice)
        # and reflow the extraction's arbitrary line wraps, then start a new
        # line at each "Category:" label. The line breaks matter for more
        # than looks: rendered inline, a parser reads "…CSS, Tailwind
        # Backend: FastAPI…" as a term called "Tailwind Backend" — we
        # verified that against the live engine. Whitespace changes only.
        body = re.sub(r"^[A-Z]{2,}(?:\s+[A-Z]{2,})*\s*", "", slice_)
        reflowed = " ".join(body.split())
        if not reflowed:
            return []
        return _split_before_labels(reflowed)
    if cv.skills_flat:
        return [", ".join(cv.skills_flat)]
    return []

"""ATS-safe export (Phase 4b): render the CV into the one classical template.

Not a resume builder — there is exactly ONE template, forever (locked in
ROADMAP 4b): single column, embedded real text, uppercase section headings
an ATS can't miss. The point is a copy of the CV that parses cleanly, not a
design product. The layout is HTML/CSS rendered by WeasyPrint; the CSS
below IS the template.

Authenticity by construction:

- Content comes only from the parsed CV plus the user's approved fixes.
- The skills section renders the RAW text of the CV's own skills section —
  never Affinda's normalized list, which can contain parser inventions
  ("CVLinter" → "Clinker"). If the raw slice isn't found, we fall back to
  the flat list, the one place normalization can leak in (documented on
  /methodology).
- Nothing is stored: the PDF is built in memory and streamed back.
"""

import html
import re
from pathlib import Path

from weasyprint import CSS, HTML
from weasyprint.text.fonts import FontConfiguration

from app.models import ApprovedFix, ParseResponse
from app.services.content_lint import skills_section_text

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"

_FONT_FACES = "".join(
    f"""
    @font-face {{
      font-family: "Liberation Sans";
      src: url("{(FONT_DIR / file).as_uri()}");
      font-weight: {weight};
      font-style: {style};
    }}"""
    for file, weight, style in [
        ("LiberationSans-Regular.ttf", "normal", "normal"),
        ("LiberationSans-Bold.ttf", "bold", "normal"),
        ("LiberationSans-Italic.ttf", "normal", "italic"),
    ]
)

# The one template. Plain enough that changing it needs a conversation.
_TEMPLATE_CSS = (
    _FONT_FACES
    + """
    @page { size: A4; margin: 16mm 18mm; }
    body {
      font-family: "Liberation Sans", sans-serif;
      font-size: 10pt;
      line-height: 1.38;
      color: #1c1a18;
      margin: 0;
    }
    a { color: inherit; text-decoration: none; }

    h1 {
      font-size: 18.5pt;
      line-height: 1.15;
      margin: 0;
    }
    .contact {
      font-size: 9pt;
      color: #55504a;
      margin: 3pt 0 0;
    }
    /* wrap between contact items, never inside one */
    .contact a { white-space: nowrap; }

    h2 {
      font-size: 9.5pt;
      letter-spacing: 1.1pt;
      margin: 12pt 0 5pt;
      padding-bottom: 2pt;
      border-bottom: 0.6pt solid #a89f94;
      break-after: avoid;
      break-inside: avoid;
    }

    p { margin: 0; }
    .entry { margin-top: 7pt; }
    /* the first entry under a heading sits on the heading's own margin */
    h2 + .entry { margin-top: 0; }
    .entry-head { display: flex; justify-content: space-between; gap: 12pt; }
    .role { font-weight: bold; }
    .dates {
      flex-shrink: 0;
      white-space: nowrap;
      font-size: 9.5pt;
      color: #55504a;
    }
    .url { font-weight: normal; color: #55504a; }

    ul { margin: 1.5pt 0 0; padding: 0; list-style: none; }
    li {
      position: relative;
      padding-left: 4.2mm;
      margin-top: 2pt;
      break-inside: avoid;
    }
    li::before { content: "•"; position: absolute; left: 0.8mm; }

    .skills p { margin-top: 1.5pt; }
    .skills p:first-of-type { margin-top: 0; }
    """
)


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


def _href(url: str) -> str:
    return url if url.startswith(("http://", "https://")) else f"https://{url}"


def _clean(value: str | None) -> str:
    """Collapse whitespace (parsed fields can carry the source layout's line
    breaks). Formatting only — never changes the user's words."""
    return " ".join(value.split()) if value else ""


def _e(value: str) -> str:
    return html.escape(value, quote=True)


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


def _entry_head(left_html: str, dates: str | None) -> str:
    date_html = f'<span class="dates">{_e(dates)}</span>' if dates else ""
    return (
        '<div class="entry-head">'
        f'<span class="role">{left_html}</span>{date_html}'
        "</div>"
    )


def _bullet_list(bullets: list[str]) -> str:
    items = "".join(f"<li>{_e(_clean(b))}</li>" for b in bullets if _clean(b))
    return f"<ul>{items}</ul>" if items else ""


def _contact_html(cv: ParseResponse) -> str:
    bits: list[str] = []
    if cv.contact.location:
        bits.append(_e(_clean(cv.contact.location)))
    if cv.contact.phone:
        bits.append(_e(_clean(cv.contact.phone)))
    if cv.contact.email:
        email = _clean(cv.contact.email)
        bits.append(f'<a href="mailto:{_e(email)}">{_e(email)}</a>')
    for site in cv.contact.websites:
        bits.append(f'<a href="{_e(_href(site))}">{_e(_display_url(site))}</a>')
    return "  ·  ".join(bits)


def _experience_html(cv: ParseResponse) -> str:
    entries = []
    for job in cv.work_experience:
        title_bits = [b for b in (_clean(job.title), _clean(job.employer)) if b]
        head = _entry_head(
            _e(", ".join(title_bits) or "Role"),
            _date_range(job.start_date, job.end_date),
        )
        entries.append(f'<div class="entry">{head}{_bullet_list(job.bullets)}</div>')
    return "".join(entries)


def _education_html(cv: ParseResponse) -> str:
    entries = []
    for edu in cv.education:
        left_bits = [
            _degree_line(_clean(edu.degree), _clean(edu.field_of_study)),
            _clean(edu.institution),
        ]
        head = _entry_head(
            _e(", ".join(b for b in left_bits if b) or "Education"),
            _date_range(edu.start_date, edu.end_date),
        )
        entries.append(f'<div class="entry">{head}</div>')
    return "".join(entries)


def _projects_html(cv: ParseResponse) -> str:
    entries = []
    for project in cv.projects:
        left = _e(_clean(project.name) or "Project")
        if project.url:
            url = _clean(project.url)
            left += (
                f'  <span class="url">(<a href="{_e(_href(url))}">'
                f"{_e(_display_url(url))}</a>)</span>"
            )
        head = _entry_head(left, _date_range(project.start_date, project.end_date))
        body = ""
        if project.description:
            body += f"<p>{_e(_clean(project.description))}</p>"
        body += _bullet_list(project.bullets)
        entries.append(f'<div class="entry">{head}{body}</div>')
    return "".join(entries)


def _skills_html(cv: ParseResponse) -> str:
    lines = _own_skills_text(cv)
    if not lines:
        return ""
    rendered = []
    for line in lines:
        m = _SKILL_LABEL.match(line)
        if m and m.start() == 0:
            # Bold the category label. Presentation only, the words are the
            # user's own.
            rendered.append(
                f"<p><strong>{_e(line[: m.end()])}</strong>{_e(line[m.end() :])}</p>"
            )
        else:
            rendered.append(f"<p>{_e(line)}</p>")
    return f'<div class="skills">{"".join(rendered)}</div>'


def _section(title: str, body: str) -> str:
    # Headings are uppercased in the markup, not via CSS text-transform:
    # the glyphs an ATS extracts must be the ones it can see.
    return f"<h2>{_e(title.upper())}</h2>{body}" if body else ""


def render_pdf(parsed: ParseResponse, fixes: list[ApprovedFix]) -> bytes:
    """The ATS-safe copy: user's content, one classical layout, real text."""
    cv = apply_fixes(parsed, fixes)
    name = _clean(cv.contact.name)

    parts = [
        "<!doctype html><html><head><meta charset='utf-8'>",
        f"<title>{_e(f'{name} CV' if name else 'CV')}</title>",
        f"<meta name='author' content='{_e(name)}'>" if name else "",
        "<meta name='generator' content='Cvlinter'>",
        "</head><body>",
    ]
    if name:
        parts.append(f"<h1>{_e(name)}</h1>")
    contact = _contact_html(cv)
    if contact:
        parts.append(f'<p class="contact">{contact}</p>')

    if cv.summary:
        parts.append(_section("Summary", f"<p>{_e(_clean(cv.summary))}</p>"))
    parts.append(_section("Experience", _experience_html(cv)))
    parts.append(_section("Education", _education_html(cv)))
    parts.append(_section("Projects", _projects_html(cv)))
    parts.append(_section("Skills", _skills_html(cv)))
    parts.append("</body></html>")

    font_config = FontConfiguration()
    pdf: bytes = HTML(string="".join(parts)).write_pdf(
        stylesheets=[CSS(string=_TEMPLATE_CSS, font_config=font_config)],
        font_config=font_config,
    )
    return pdf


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
    """The candidate's own skills section, verbatim, or nothing.

    Affinda's flat skill list (`cv.skills_flat`) is inferred from prose
    anywhere in the CV — job titles, generic nouns, whatever the taxonomy
    fuzzy-matches — not scraped from a section the candidate wrote. A CV
    with no skills heading at all can still produce a hundred such
    "skills" (confirmed live: "architecture" in a bullet read as "AutoCAD
    Architecture"). Rendering that list as an organized "Skills" section in
    the export would fabricate a section that never existed in the source
    CV, which the export can never do (ROADMAP 4b). Without a detected
    heading, the export simply has no skills section — same as the CV.
    """
    slice_ = skills_section_text(cv.raw) if cv.raw else None
    if not slice_:
        return []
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

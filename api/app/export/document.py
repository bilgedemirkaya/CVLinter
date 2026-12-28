"""The export document as HTML: one section builder per part of the CV,
each line tagged with its original text so the preview can edit it.
"""

import html
import re
from collections.abc import Mapping, Sequence

from app.checks.content import skills_section_text
from app.checks.text_match import (
    BOLD_MARKER,
    BOLD_PATTERN,
    FixKey,
    project_label,
    revision_for,
    role_label,
    without_bold,
)
from app.models import (
    SECTION_HEADING_MARKERS,
    Education,
    ParseResponse,
    heading_spans,
)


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


# The one piece of formatting the editor can produce (the convention itself
# lives in text_match). It travels through the whole pipeline as text, never
# as HTML: fixes stay plain strings, the data-source keys stay stable, and
# apply_fixes still matches exactly.
def _rich(value: str) -> str:
    """CV text as HTML: escaped first, then the markers become <strong>.

    Order matters and is the whole security argument. Escaping runs before
    the substitution, so a user typing "<b>" or "<script>" gets escaped text
    and the only tag that can appear is the one this function writes.

    The class marks bold the USER asked for, which is what lets the editor
    turn it back into markers when they reopen the line. The skills
    section's inferred category label is bold too, and must not become an
    explicit marker just because someone edited the line.
    """
    return BOLD_PATTERN.sub(r'<strong class="bold">\1</strong>', _e(value))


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


def shown_text(source: str, where: str, overrides: Mapping[FixKey, str]) -> str:
    """What to render for an editable piece: the user's revision if they made
    one, the original otherwise. An empty revision means they deleted the
    piece, so this returns "" and the caller renders nothing at all."""
    revised = revision_for(source, where, overrides)
    return _clean(source if revised is None else revised)


def _rendered_span(
    source: str,
    where: str,
    sources: Mapping[str, str] | None,
    overrides: Mapping[FixKey, str],
    cls: str = "",
) -> str:
    """A rendered string (a title, an employer, a date range) that inline
    editing keys on directly: the original rendered text is the stable
    data-source, and an edit overrides it at render time in both the
    preview and the PDF. Overridden text gets the wash, deleted text
    disappears."""
    shown = shown_text(source, where, overrides)
    if not shown:
        return ""
    classes = " ".join(c for c in (cls, "fixed-mark" if shown != source else "") if c)
    class_attr = f' class="{classes}"' if classes else ""
    edit_attr = (
        f' data-source="{_e(source)}" data-where="{_e(where)}"'
        if sources is not None
        else ""
    )
    return f"<span{class_attr}{edit_attr}>{_rich(shown)}</span>"


def _entry_head(
    left_html: str,
    dates: str | None,
    where: str,
    sources: Mapping[str, str] | None,
    overrides: Mapping[FixKey, str],
) -> str:
    date_html = (
        _rendered_span(dates, where, sources, overrides, cls="dates") if dates else ""
    )
    if not left_html and not date_html:
        return ""
    return f'<div class="entry-head"><span>{left_html}</span>{date_html}</div>'


def _lead_rest(
    lead: str,
    rest: str,
    where: str,
    sources: Mapping[str, str] | None,
    overrides: Mapping[FixKey, str],
) -> str:
    """Classic entry line: the lead (title, institution, project name) bold,
    the rest regular. Both are the user's own extracted words, and both are
    editable pieces in the preview. The comma joins what survived: deleting
    either side must not leave it dangling, and a lead that already ends in
    one must not get a second (the mapper strips extraction's separators, but
    a user can type their own)."""
    lead_html = (
        _rendered_span(lead, where, sources, overrides, cls="role-title")
        if lead
        else ""
    )
    rest_html = _rendered_span(rest, where, sources, overrides) if rest else ""
    if lead_html and rest_html:
        joiner = "" if shown_text(lead, where, overrides).endswith(",") else ","
        return f"{lead_html}{joiner} {rest_html}"
    return lead_html or rest_html


def _mark_attr(text: str, marks: frozenset[str]) -> str:
    """Preview-only wash on text an approved fix replaced."""
    return ' class="fixed-mark"' if text in marks else ""


def _edit_attrs(text: str, where: str, sources: Mapping[str, str] | None) -> str:
    """Preview-only handles for inline editing: the pre-fix original this
    line replaces (what a manual edit must key on, exactly what apply_fixes
    matches) and a location label for the changelog. None means the PDF
    path, which carries no editing handles."""
    if sources is None:
        return ""
    original = sources.get(text, text)
    return f' data-source="{_e(original)}" data-where="{_e(where)}"'


def _bullet_list(
    bullets: list[str],
    marks: frozenset[str],
    where: str = "",
    sources: Mapping[str, str] | None = None,
) -> str:
    items = "".join(
        f"<li{_mark_attr(b, marks)}{_edit_attrs(b, where, sources)}>"
        f"{_rich(_clean(b))}</li>"
        for b in bullets
        if _clean(b)
    )
    return f"<ul>{items}</ul>" if items else ""


def _add_key(key: str) -> str:
    """Sentinel fix key for a field the parse didn't find: a fix keyed on
    it ADDS the value (the changelog shows these as additions)."""
    return f"__add-{key}__"


def _editable_field(
    value: str | None,
    key: str,
    label: str,
    where: str,
    sources: Mapping[str, str] | None,
    overrides: Mapping[FixKey, str],
    href_prefix: str | None = None,
) -> str:
    """A single short field (a phone number, a project link). Present:
    editable in the preview, a link in the PDF where that makes sense.
    Missing: a preview-only add slot until a fix supplies the value. An
    empty label means no slot, so the field only ever shows if the CV has
    it. Plain text in the preview even when the PDF links it: the editor
    owns clicks on the document, and an anchor would swallow them."""
    src = _clean(value or "")
    sentinel = _add_key(key)
    if src:
        source_key = src
    elif revision_for(sentinel, where, overrides):
        source_key = sentinel
    elif sources is not None and label:
        return (
            f'<span class="add-slot" data-source="{_e(sentinel)}"'
            f' data-where="{_e(where)}">+ {_e(label)}</span>'
        )
    else:
        return ""
    shown = shown_text(source_key, where, overrides)
    if not shown:  # deleted
        return ""
    if sources is None:
        if href_prefix is not None:
            href = href_prefix + shown if href_prefix else _href(shown)
            return f'<a href="{_e(href)}">{_rich(shown)}</a>'
        return f"<span>{_rich(shown)}</span>"
    mark = ' class="fixed-mark"' if shown != src else ""
    return (
        f'<span{mark} data-source="{_e(source_key)}" data-where="{_e(where)}">'
        f"{_rich(shown)}</span>"
    )


def _contact_html(
    cv: ParseResponse,
    sources: Mapping[str, str] | None,
    overrides: Mapping[FixKey, str],
) -> str:
    contact = cv.contact
    bits = [
        _editable_field(
            contact.location, "location", "location", "contact", sources, overrides
        ),
        _editable_field(contact.phone, "phone", "phone", "contact", sources, overrides),
        _editable_field(
            contact.email,
            "email",
            "email",
            "contact",
            sources,
            overrides,
            href_prefix="mailto:",
        ),
        *(
            _editable_field(
                _display_url(site),
                f"website-{i}",
                "",
                "contact",
                sources,
                overrides,
                "",
            )
            for i, site in enumerate(contact.websites)
        ),
    ]
    return "  ·  ".join(b for b in bits if b)


def _experience_html(
    cv: ParseResponse,
    marks: frozenset[str],
    sources: Mapping[str, str] | None = None,
    overrides: Mapping[FixKey, str] | None = None,
) -> str:
    overrides = overrides or {}
    entries = []
    for job in cv.work_experience:
        title, employer = _clean(job.title), _clean(job.employer)
        where = role_label(job.employer, job.title)
        left = _lead_rest(title, employer, where, sources, overrides)
        # the placeholder is for a parse that found no title or employer, not
        # for a user who deleted both
        if not left and not (title or employer):
            left = "Role"
        head = _entry_head(
            left, _date_range(job.start_date, job.end_date), where, sources, overrides
        )
        body = _bullet_list(job.bullets, marks, where, sources)
        if not head and not body:
            continue
        entries.append(f'<div class="entry">{head}{body}</div>')
    return "".join(entries)


_LINE_SEPARATORS = " ,;:·|–—-"


def _education_parts(edu: Education) -> tuple[str, str]:
    """(bold lead, rest) for an education line, in the candidate's own words
    whenever we have them. Reassembling Affinda's degree and major fragments
    reworded 46 of 80 corpus entries ("Physics, Physics"); the entry's own
    text, dates removed, keeps the words and their order.

    The institution leads in bold only when the line starts with it. When it
    doesn't (the degree comes first, say), the whole line prints as written
    rather than being split at a guess.
    """
    institution = _clean(edu.institution)
    line = _clean(edu.line)
    if not line:
        return institution, _degree_line(_clean(edu.degree), _clean(edu.field_of_study))
    if institution and line.startswith(institution):
        return institution, line[len(institution) :].strip(_LINE_SEPARATORS)
    return "", line


def _education_html(
    cv: ParseResponse,
    sources: Mapping[str, str] | None = None,
    overrides: Mapping[FixKey, str] | None = None,
) -> str:
    overrides = overrides or {}
    entries = []
    for edu in cv.education:
        if edu.is_fragment():
            # text lifted from elsewhere in the CV, not an entry; the report
            # flags it (education-fragment) rather than printing it here
            continue
        institution = _clean(edu.institution)
        lead, degree = _education_parts(edu)
        where = institution or "education"
        left = _lead_rest(lead, degree, where, sources, overrides)
        if not left and not (institution or degree):
            left = "Education"
        head = _entry_head(
            left, _date_range(edu.start_date, edu.end_date), where, sources, overrides
        )
        if not head:
            continue
        entries.append(f'<div class="entry">{head}</div>')
    return "".join(entries)


def _projects_html(
    cv: ParseResponse,
    marks: frozenset[str],
    sources: Mapping[str, str] | None = None,
    overrides: Mapping[FixKey, str] | None = None,
) -> str:
    overrides = overrides or {}
    entries = []
    for i, project in enumerate(cv.projects):
        where = project_label(project.name)
        left = _lead_rest(
            _clean(project.name) or "Project", "", where, sources, overrides
        )
        # A project without a link is a claim nobody can check, so the preview
        # asks for one. Shown as the shortened URL, editable like any other
        # field, a real link in the PDF.
        url_key = f"project-url-{i}"
        url_src = _clean(project.url)
        link = _editable_field(
            _display_url(url_src) if url_src else None,
            url_key,
            "link",
            where,
            sources,
            overrides,
            href_prefix="",
        )
        if link:
            # parentheses belong around a URL, not around the "+ link" prompt
            has_url = bool(url_src or revision_for(_add_key(url_key), where, overrides))
            left += f'  <span class="url">({link})</span>' if has_url else f"  {link}"
        head = _entry_head(
            left,
            _date_range(project.start_date, project.end_date),
            where,
            sources,
            overrides,
        )
        body = ""
        # a description the user cleared arrives here as an empty string
        description = project.description or ""
        if _clean(description):
            body += (
                f"<p{_mark_attr(description, marks)}"
                f"{_edit_attrs(description, where, sources)}>"
                f"{_rich(_clean(description))}</p>"
            )
        body += _bullet_list(project.bullets, marks, where, sources)
        if not head and not body:
            continue
        entries.append(f'<div class="entry">{head}{body}</div>')
    return "".join(entries)


def _skills_html(
    cv: ParseResponse,
    sources: Mapping[str, str] | None = None,
    overrides: Mapping[FixKey, str] | None = None,
) -> str:
    """Each category line is an editable unit, overridden at render time
    like the other rendered strings; the label re-bolds from whatever the
    edited line says."""
    overrides = overrides or {}
    lines = _own_skills_text(cv)
    if not lines:
        return ""
    rendered = [
        row for line in lines if (row := _skills_line(line, line, sources, overrides))
    ]
    # rows the user added, in the order they added them
    rendered += [
        row
        for key in _added_skill_keys(overrides)
        if (row := _skills_line(key, "", sources, overrides))
    ]
    # nothing left means no section, in the preview exactly as in the PDF
    if not rendered:
        return ""
    if sources is not None:
        # preview only: one empty row, always at the end
        slot = _add_key(f"skills-{_next_skill_index(overrides)}")
        rendered.append(
            f'<p><span class="add-slot" data-source="{_e(slot)}"'
            ' data-where="skills">+ add a line</span></p>'
        )
    return f'<div class="skills">{"".join(rendered)}</div>'


_ADDED_SKILL_KEY = re.compile("^" + _add_key(r"skills-(\d+)") + "$")


def skills_rows(cv: ParseResponse, overrides: Mapping[FixKey, str]) -> list[str]:
    """The skills section as it reads after the user's edits: the CV's own
    rows, minus deleted ones, then the rows they added. What the export
    shows, and what job match compares against."""
    rows = [shown_text(line, "skills", overrides) for line in _own_skills_text(cv)]
    rows += [
        shown_text(key, "skills", overrides) for key in _added_skill_keys(overrides)
    ]
    return [row for row in rows if row]


def _added_skill_keys(overrides: Mapping[FixKey, str]) -> list[str]:
    """The sentinels for skills rows the user added, lowest index first."""
    keyed = sorted(
        (int(m.group(1)), key)
        for (_, key), revised in overrides.items()
        if (m := _ADDED_SKILL_KEY.match(key)) and _clean(revised)
    )
    return [key for _, key in keyed]


def _next_skill_index(overrides: Mapping[FixKey, str]) -> int:
    """One past the highest index ever used, so filling the empty row never
    reuses a key (a deleted row's key stays spent)."""
    used = [
        int(m.group(1)) for _, key in overrides if (m := _ADDED_SKILL_KEY.match(key))
    ]
    return max(used) + 1 if used else 0


def _skills_line(
    source: str,
    original: str,
    sources: Mapping[str, str] | None,
    overrides: Mapping[FixKey, str],
) -> str:
    """One skills row. `original` is the CV's own text for it, empty for a
    row the user added, so only a real revision gets the wash."""
    shown = shown_text(source, "skills", overrides)
    if not shown:  # deleted, or an added row with nothing in it
        return ""
    class_attr = ' class="fixed-mark"' if shown != original else ""
    edit_attr = (
        f' data-source="{_e(source)}" data-where="skills"'
        if sources is not None
        else ""
    )
    label = _SKILL_LABEL.match(shown)
    if BOLD_MARKER in shown or not (label and label.start() == 0):
        # explicit bold wins over the inferred category label
        body = _rich(shown)
    else:
        # Bold the category label. Presentation only, the words are the
        # user's own.
        body = f"<strong>{_e(shown[: label.end()])}</strong>{_e(shown[label.end() :])}"
    return f"<p{class_attr}{edit_attr}>{body}</p>"


# The classic order; a user's reorder is validated against these names.
_SECTION_KEYS = ("summary", "skills", "experience", "projects", "education")


def _ordered_keys(order: Sequence[str]) -> list[str]:
    """The user's order first (unknown names dropped), then whatever they
    didn't mention in the classic order — a stale or partial order can
    never lose a section."""
    requested = [key for key in order if key in _SECTION_KEYS]
    seen = set(requested)
    return requested + [key for key in _SECTION_KEYS if key not in seen]


def _section(
    key: str,
    title: str,
    body: str,
    sources: Mapping[str, str] | None,
    overrides: Mapping[FixKey, str],
) -> str:
    # Headings are uppercased in the markup, not via CSS text-transform:
    # the glyphs an ATS extracts must be the ones it can see. An edited
    # heading is uppercased the same way; the case is the template's, the
    # words are the user's.
    if not body:
        return ""
    source = title.upper()
    shown = shown_text(source, f"{key} heading", overrides)
    # a heading cleared to nothing removes the section it heads: a body with
    # no heading is worse for extraction than no section at all
    if not shown:
        return ""
    mark = ' class="fixed-mark"' if shown != source else ""
    edit = (
        f' data-source="{_e(source)}" data-where="{_e(f"{key} heading")}"'
        if sources is not None
        else ""
    )
    # Preview only: plain buttons on the heading move the section. Tried a
    # drag handle (2026-08-02); the affordance read as decoration, and
    # labelled buttons say what they do.
    controls = (
        '<span class="sec-controls">'
        f'<button type="button" data-move="up" data-section="{_e(key)}">'
        "move up</button>"
        f'<button type="button" data-move="down" data-section="{_e(key)}">'
        "move down</button>"
        "</span>"
        if sources is not None
        else ""
    )
    return f"<h2><span{mark}{edit}>{_e(shown.upper())}</span>{controls}</h2>{body}"


def document_html(
    cv: ParseResponse,
    marks: frozenset[str],
    css: str | None = None,
    sources: Mapping[str, str] | None = None,
    overrides: Mapping[FixKey, str] | None = None,
    order: Sequence[str] = (),
) -> tuple[str, list[str]]:
    """The one document both renderers consume, plus which sections it
    rendered (in order, for the preview's move controls); css inlines for
    the preview."""
    overrides = overrides or {}
    name_src = _clean(cv.contact.name)
    name_key = name_src or _add_key("name")
    # deleting the name puts the add slot back, same as a parse that missed it
    name = (
        shown_text(name_key, "name", overrides)
        if name_src
        else _clean(revision_for(name_key, "name", overrides) or "")
    )
    parts = [
        "<!doctype html><html><head><meta charset='utf-8'>",
        f"<title>{_e(f'{without_bold(name)} CV' if name else 'CV')}</title>",
        f"<meta name='author' content='{_e(without_bold(name))}'>" if name else "",
        "<meta name='generator' content='Cvlinter'>",
        f"<style>{css}</style>" if css else "",
        "</head><body>",
    ]
    if name:
        parts.append(
            f"<h1>{_rendered_span(name_key, 'name', sources, overrides)}</h1>"
            if sources is not None
            else f"<h1>{_rich(name)}</h1>"
        )
    elif sources is not None:
        parts.append(
            f'<h1><span class="add-slot" data-source="{_e(_add_key("name"))}"'
            ' data-where="name">+ name</span></h1>'
        )
    contact = _contact_html(cv, sources, overrides)
    if contact:
        parts.append(f'<p class="contact">{contact}</p>')

    summary_html = (
        f"<p{_mark_attr(cv.summary, marks)}"
        f"{_edit_attrs(cv.summary, 'summary', sources)}>"
        f"{_rich(_clean(cv.summary))}</p>"
        if cv.summary
        else ""
    )
    bodies = {
        "summary": ("Summary", summary_html),
        "skills": ("Skills", _skills_html(cv, sources, overrides)),
        "experience": ("Experience", _experience_html(cv, marks, sources, overrides)),
        "projects": ("Projects", _projects_html(cv, marks, sources, overrides)),
        "education": ("Education", _education_html(cv, sources, overrides)),
    }
    # a section that rendered nothing (empty, or deleted) is not in the
    # document and must not appear in the preview's move controls either
    rendered = []
    for key in _ordered_keys(order):
        title, body = bodies[key]
        section_html = _section(key, title, body, sources, overrides)
        if not section_html:
            continue
        rendered.append(key)
        parts.append(section_html)
    parts.append("</body></html>")
    return "".join(parts), rendered


# A category label: one capitalized word, optionally "& another", then a
# colon — "Frontend:", "ML & Data:". Spaces are deliberately excluded so a
# skill before the label ("…, C++ Frontend:") can never be swallowed.
_SKILL_LABEL = re.compile(r"\b[A-Z][A-Za-z+]*(?:\s*&\s*[A-Z][A-Za-z+]*)?:")


def split_before_labels(reflowed: str) -> list[str]:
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
    CV, which the export can never do (docs/history.md 4b). Without a detected
    heading, the export simply has no skills section — same as the CV.
    """
    slice_ = skills_section_text(cv.raw) if cv.raw else None
    if not slice_:
        return []
    # Drop the heading itself (the slice starts at it) and reflow the
    # extraction's arbitrary line wraps, then start a new line at each
    # "Category:" label. The line breaks matter for more than looks:
    # rendered inline, a parser reads "…CSS, Tailwind Backend: FastAPI…"
    # as a term called "Tailwind Backend" — we verified that against the
    # live engine. Whitespace changes only.
    heading = heading_spans(slice_, SECTION_HEADING_MARKERS["skills"])
    body = slice_[heading[0][1] :].lstrip(": ") if heading else slice_
    reflowed = " ".join(body.split())
    if not reflowed:
        return []
    return split_before_labels(reflowed)

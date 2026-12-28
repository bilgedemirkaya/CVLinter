"""Map Affinda's raw document JSON to our ParseResponse.

Affinda wraps most values in annotations ({raw, parsed, confidence, ...}) and
field names differ between extractor generations (e.g. `jobTitle` vs
`workExperienceJobTitle`), so lookups tolerate both shapes. The raw document
is always returned alongside the mapped fields, so any mapping gap is visible
and quick to fix.
"""

import re
from typing import Any

from app.checks.text_match import URL_PATTERN, URL_TRAILING
from app.models import (
    SECTION_HEADING_MARKERS,
    ContactInfo,
    Education,
    OriginalSection,
    ParseResponse,
    PayInputs,
    Project,
    SkillCategory,
    WorkExperience,
    heading_spans,
)


def _unwrap(value: Any) -> Any:
    """Unwrap an Affinda annotation ({raw, parsed, ...}) to its value."""
    if isinstance(value, dict) and ("parsed" in value or "raw" in value):
        parsed = value.get("parsed")
        return parsed if parsed is not None else value.get("raw")
    return value


def _text(value: Any) -> str | None:
    """Coerce an Affinda value (annotation, dict, or scalar) to display text."""
    value = _unwrap(value)
    if isinstance(value, dict):
        for key in (
            "raw",
            "formatted",
            "name",
            "text",
            "value",
            "education",
            "url",
            "formattedNumber",
            "rawText",
        ):
            if isinstance(value.get(key), str) and value[key]:
                return value[key]
        # candidateName parsed shape: {firstName, familyName, ...} where each
        # part may itself be an annotation — recurse to unwrap.
        parts = (
            _text(value.get(key)) for key in ("firstName", "middleName", "familyName")
        )
        name = " ".join(p for p in parts if p)
        return name or None
    if isinstance(value, (str, int, float)):
        text = str(value).strip()
        return text or None
    return None


def _first(entry: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if entry.get(key) is not None:
            return entry[key]
    return None


# Separators a CV puts BETWEEN two fields, which extraction leaves attached
# to one of them. A trailing period is not in the set: "Inc." and "Ph.D." end
# that way legitimately.
_FIELD_SEPARATORS = " ,;:·|–—-"


def _label(value: Any) -> str | None:
    """A short field the template joins with others: a job title, an
    employer, an institution.

    "Software Engineer, Akkio" in the CV comes back as title "Software
    Engineer," with the comma attached, and the template adds its own
    comma when it joins title to employer, so the export read
    "Software Engineer,, Akkio". Confirmed live 2026-08-10.
    """
    text = _text(value)
    if not text:
        return None
    # "Akamai Technologies, Application Networking\nTeam": a name wrapped
    # onto two lines in the PDF reached messages with the break in it
    return " ".join(text.split()).strip(_FIELD_SEPARATORS) or None


def _text_list(value: Any) -> list[str]:
    items = _unwrap(value)
    if not isinstance(items, list):
        items = [items] if items is not None else []
    return [text for item in items if (text := _text(item))]


def _date_range(entry: dict[str, Any], *keys: str) -> tuple[str | None, str | None]:
    """Extract (start, end) from a dateRange annotation or v2-style `dates`."""
    dr = _unwrap(_first(entry, *keys, "dates"))
    if not isinstance(dr, dict):
        return None, None

    if "start" in dr or "end" in dr:
        start = dr.get("start") if isinstance(dr.get("start"), dict) else {}
        end = dr.get("end") if isinstance(dr.get("end"), dict) else {}
        start = _unwrap(start) or {}
        end = _unwrap(end) or {}
        end_text = "Present" if end.get("isCurrent") else _text(end.get("date"))
        return _text(start.get("date")), end_text

    end_text = "Present" if dr.get("isCurrent") else _text(dr.get("endDate"))
    return _text(dr.get("startDate")), end_text


_BULLET_PREFIX = re.compile(r"^[\s•‣◦⁃·\-\*\+>]+")


def _bullets(value: Any) -> list[str]:
    text = _text(value)
    if not text:
        return []
    lines = (_BULLET_PREFIX.sub("", line).strip() for line in text.splitlines())
    return [line for line in lines if line]


def _entries(data: dict[str, Any], key: str) -> list[dict[str, Any]]:
    entries = _unwrap(data.get(key))
    if not isinstance(entries, list):
        return []
    return [_unwrap(e) for e in entries if isinstance(_unwrap(e), dict)]


def _url_in(text: str | None) -> str | None:
    match = URL_PATTERN.search(text or "")
    if not match:
        return None
    return match.group().rstrip(URL_TRAILING) or None


def _is_only_a_link(text: str) -> bool:
    """Is this line nothing but a link?

    Extraction often puts a project's URL on its own line, which then becomes
    a bullet that makes no claim: the template already shows the link beside
    the project name, so rendering it again reads as a duplicate. Confirmed
    live 2026-08-11 ("VisProbe (github.com/...)" with the same URL repeated
    as its first bullet).
    """
    match = URL_PATTERN.search(text)
    if not match:
        return False
    rest = (text[: match.start()] + text[match.end() :]).strip(" ()[]<>.,;:|-")
    return not rest


# A link as CVs write it next to a project name, including the bare domains
# URL_PATTERN deliberately refuses: "cv-linter.vercel.app" is indistinguishable
# from "Node.js" by shape alone, so this pattern is only ever applied inside
# the gap between a project's name and its first bullet, where a domain can't
# be anything else.
_PROJECT_LINK = re.compile(r"(?:https?://)?(?:[\w-]+\.)+[a-z]{2,}(?:/\S*)?", re.I)
# how far past the name a link can sit before it stops being this project's
_PROJECT_LINK_WINDOW = 90


def _projects_slice(data: dict[str, Any]) -> str:
    """The projects section as extracted, up to the next section's heading."""
    raw = data.get("rawText")
    if not isinstance(raw, str):
        return ""
    starts = heading_spans(raw, SECTION_HEADING_MARKERS["projects"])
    if not starts:
        return ""
    _, body = starts[0]
    ends = [
        start
        for section, headings in SECTION_HEADING_MARKERS.items()
        if section != "projects"
        for start, _ in heading_spans(raw, headings, allow_colon=False)
        if start >= body
    ]
    return raw[body : min(ends)] if ends else raw[body:]


def _project_link_from_raw(projects_text: str, name: str | None) -> str | None:
    """The link a CV puts right after a project name.

    Affinda returns it in neither projectTitle nor projectDescription: 51 of
    53 project entries in the corpus came back with no link at all, while the
    text sat in the extraction between the name and the first bullet. Losing
    it means the exported CV drops the reader's only way to see the work.
    Confirmed live 2026-09-02.
    """
    if not (name and projects_text):
        return None
    at = projects_text.find(name)
    if at < 0:
        return None
    gap = projects_text[at + len(name) : at + len(name) + _PROJECT_LINK_WINDOW]
    gap = gap.split("\u2022")[0]  # the first bullet ends this project's header
    match = _PROJECT_LINK.search(gap)
    return match.group().rstrip(URL_TRAILING) if match else None


# How CVs write a project header: one to four capitalised words, then the
# link in brackets. Narrow on purpose, and only ever applied inside the
# projects slice, because this is the pattern the extraction runs together
# when it collapses the line breaks.
_PROJECT_HEADER = re.compile(
    r"(?:(?<=\s)|^)"
    r"(?P<name>[A-Z][\w+.\-]*(?:\s[A-Z][\w+.\-]*){0,3})\s*"
    r"\(\s*(?P<url>(?:https?://)?(?:[\w-]+\.)+[a-z]{2,}(?:/\S*?)?)\s*\)"
)


def _project_headers(projects_text: str) -> list[re.Match[str]]:
    """Every "Name (link)" header in the projects section, in order."""
    return list(_PROJECT_HEADER.finditer(projects_text))


def projects_listed_vs_returned(data: dict[str, Any]) -> tuple[int, int]:
    """How many projects the CV lists, and how many the parser returned.

    The detectors need this because the mapper repairs a merged section from
    the CV's own text: afterwards the parse looks right, while the FILE still
    runs two projects together and any other ATS will merge them again.
    """
    return (
        len(_project_headers(_projects_slice(data))),
        len(_entries(data, "project")),
    )


def _split_projects_from_raw(projects_text: str) -> list[Project]:
    """Re-segment the projects section from the CV's own text.

    Affinda hands back one entry per project until it loses a heading, and
    then it appends the next project to the previous one's description: the
    second name disappears and its work is filed under the first. Live
    2026-09-02, where "PROJECTS VisProbe (link) ... CVLinter (link) ..."
    came back as a single VisProbe entry. Same principle as the skills
    section: when the parser's structure is wrong, fall back to the
    candidate's own words.
    """
    headers = _project_headers(projects_text)
    projects = []
    for i, header in enumerate(headers):
        end = headers[i + 1].start() if i + 1 < len(headers) else len(projects_text)
        body = " ".join(projects_text[header.end() : end].split()).strip(" .-|")
        projects.append(
            Project(
                name=header.group("name"),
                url=header.group("url").rstrip(URL_TRAILING),
                description=body or None,
            )
        )
    return projects


def _map_contact(data: dict[str, Any]) -> ContactInfo:
    return ContactInfo(
        # the name as written: Affinda's name parts split a word where a PDF
        # draws an accent apart from its letter, so a repair can't reach it
        # there (app.parsing.letters). Same text as the parts on all 33
        # corpus CVs otherwise.
        name=_raw_of(data.get("candidateName"))
        or _text(_first(data, "candidateName", "name")),
        email=next(iter(_text_list(_first(data, "email", "emails"))), None),
        phone=next(iter(_text_list(_first(data, "phoneNumber", "phoneNumbers"))), None),
        location=_text(data.get("location")),
        websites=_text_list(_first(data, "website", "websites", "linkedin")),
    )


def _map_pay_inputs(data: dict[str, Any]) -> PayInputs:
    """Years of experience and where the candidate is, from Affinda's own
    totals and its geocoded location. Anything missing stays None and the
    user fills it in."""
    years = _unwrap(data.get("totalYearsExperience"))
    location = _unwrap(data.get("location"))
    place = location if isinstance(location, dict) else {}
    code = place.get("countryCode")
    city = place.get("city")
    return PayInputs(
        years_experience=float(years) if isinstance(years, int | float) else None,
        country_code=code.upper() if isinstance(code, str) and len(code) == 2 else None,
        city=city if isinstance(city, str) and city.strip() else None,
    )


def _map_work_experience(data: dict[str, Any]) -> list[WorkExperience]:
    result = []
    for entry in _entries(data, "workExperience"):
        start, end = _date_range(
            entry, "workExperienceDates", "workExperienceDateRange"
        )
        result.append(
            WorkExperience(
                employer=_label(
                    _first(entry, "workExperienceOrganization", "organization")
                ),
                title=_label(_first(entry, "workExperienceJobTitle", "jobTitle")),
                start_date=start,
                end_date=end,
                bullets=_bullets(
                    _first(entry, "workExperienceDescription", "jobDescription")
                ),
            )
        )
    return result


_EDUCATION_DETAIL_MARKERS = ("\u2022", "\u25e6", "\u25aa", "\u2023", "\u2043")
# the longest genuine entry in the corpus is 120 characters; coursework runs
# into the hundreds
_MAX_EDUCATION_LINE = 140


def _education_line(annotation: Any, entry: dict[str, Any]) -> str | None:
    """The candidate's own text for one education entry, dates removed.

    Affinda returns the whole entry as `raw` and the dates as their own
    annotation; taking the dates out leaves the words in the order the
    candidate wrote them. Where the dates sat mid-line, the two halves join.
    """
    text = _raw_of(annotation)  # the wrapper carries the raw text, not the entry
    if not text:
        return None
    dates = _raw_of(_first(entry, "educationDates", "educationDateRange", "dates"))
    if dates:
        text = text.replace(dates, " ")
    # Details after a bullet (GPA, honours) aren't part of the entry's line.
    for marker in _EDUCATION_DETAIL_MARKERS:
        text = text.split(marker)[0]
    line = " ".join(text.split()).strip(_FIELD_SEPARATORS)
    # Longer than any school-plus-degree means a coursework list came along
    # with no bullet to cut at; the reassembled fields are safer there.
    return line if line and len(line) <= _MAX_EDUCATION_LINE else None


def _map_education(data: dict[str, Any]) -> list[Education]:
    result = []
    annotations = _unwrap(data.get("education"))
    for annotation in annotations if isinstance(annotations, list) else []:
        entry = _unwrap(annotation)
        if not isinstance(entry, dict):
            continue
        start, end = _date_range(entry, "educationDates", "educationDateRange")
        # Majors arrive as fragments with stray punctuation from the raw text
        # (e.g. "Engineering,", "Computer") — clean each before joining.
        majors = [m.strip(" ,;.") for m in _text_list(entry.get("educationMajor"))]
        result.append(
            Education(
                line=_education_line(annotation, entry),
                institution=_label(
                    _first(entry, "educationOrganization", "organization")
                ),
                degree=_label(_first(entry, "educationAccreditation", "accreditation")),
                field_of_study=", ".join(m for m in majors if m) or None,
                start_date=start,
                end_date=end,
            )
        )
    return result


def _map_projects(data: dict[str, Any]) -> list[Project]:
    result = []
    projects_text = _projects_slice(data)
    entries = _entries(data, "project")
    # More headers in the CV's own text than entries the parser returned means
    # it ran two projects together, so re-segment from the text instead.
    if len(_project_headers(projects_text)) > len(entries):
        return _split_projects_from_raw(projects_text)
    for entry in entries:
        start, end = _date_range(entry, "projectDates", "projectDateRange")
        description = _text(_first(entry, "projectDescription", "description"))
        # the link is lifted into the entry head, so a bullet that is only
        # that link would render it twice
        bullets = [b for b in _bullets(description) if not _is_only_a_link(b)]
        # A single bullet reads as a one-liner (use the cleaned line, without
        # the "• " prefix); multiple bullets render as a list.
        name = _label(_first(entry, "projectTitle", "title", "name"))
        result.append(
            Project(
                name=name,
                description=bullets[0] if len(bullets) == 1 else None,
                bullets=bullets if len(bullets) > 1 else [],
                url=_url_in(description) or _project_link_from_raw(projects_text, name),
                start_date=start,
                end_date=end,
            )
        )
    return result


def _map_skills(data: dict[str, Any]) -> tuple[list[SkillCategory], list[str]]:
    grouped: dict[str | None, list[str]] = {}
    flat: list[str] = []
    seen: set[str] = set()  # skills repeat once per CV mention; show each once
    for item in _unwrap(_first(data, "skill", "skills")) or []:
        unwrapped = _unwrap(item)
        name = _text(unwrapped)
        if not name or name.lower() in seen:
            continue
        seen.add(name.lower())
        category = unwrapped.get("category") if isinstance(unwrapped, dict) else None
        grouped.setdefault(category if isinstance(category, str) else None, []).append(
            name
        )
        flat.append(name)
    categories = [
        SkillCategory(category=category, skills=skills)
        for category, skills in grouped.items()
    ]
    return categories, flat


def _raw_of(value: Any) -> str | None:
    """The original text of an annotation, before any parsing."""
    if isinstance(value, dict) and isinstance(value.get("raw"), str):
        return value["raw"].strip() or None
    return None


def _raw_blocks(data: dict[str, Any], key: str) -> list[str]:
    entries = data.get(key)
    if not isinstance(entries, list):
        return []
    return [raw for e in entries if (raw := _raw_of(e))]


def _skills_heading_end(raw_text: str) -> int | None:
    """Where the skills heading stops, so the section's own text starts.
    Same matcher the export and the lint use: one definition of a heading."""
    spans = heading_spans(raw_text, SECTION_HEADING_MARKERS["skills"])
    return spans[0][1] if spans else None


def build_original_sections(doc: dict[str, Any]) -> list[OriginalSection]:
    """Reconstruct the CV as extracted, one block per entry, from annotation
    raw texts (plus a rawText heuristic for the skills section, which has no
    single annotation)."""
    data = doc.get("data") or {}
    sections: list[OriginalSection] = []

    contact_bits = [
        _raw_of(data.get("candidateName")),
        *(_raw_of(e) for e in data.get("email") or []),
        *(_raw_of(p) for p in data.get("phoneNumber") or []),
        *(_raw_of(w) for w in data.get("website") or []),
        _raw_of(data.get("location")),
    ]
    if any(contact_bits):
        sections.append(
            OriginalSection(title="Contact", blocks=[b for b in contact_bits if b])
        )

    if summary := _raw_of(data.get("summary")):
        sections.append(OriginalSection(title="Summary", blocks=[summary]))

    for title, key in (
        ("Experience", "workExperience"),
        ("Education", "education"),
        ("Projects", "project"),
    ):
        if blocks := _raw_blocks(data, key):
            sections.append(OriginalSection(title=title, blocks=blocks))

    raw_text = data.get("rawText")
    if isinstance(raw_text, str):
        end = _skills_heading_end(raw_text)
        if end is not None and (skills_text := raw_text[end:].strip()):
            sections.append(OriginalSection(title="Skills", blocks=[skills_text]))

    return sections


def map_resume(doc: dict[str, Any]) -> ParseResponse:
    data = doc.get("data") or {}
    skill_categories, skills_flat = _map_skills(data)

    return ParseResponse(
        contact=_map_contact(data),
        pay_inputs=_map_pay_inputs(data),
        summary=_text(data.get("summary")),
        work_experience=_map_work_experience(data),
        education=_map_education(data),
        projects=_map_projects(data),
        skill_categories=skill_categories,
        skills_flat=skills_flat,
        original_sections=build_original_sections(doc),
        raw=doc,
    )

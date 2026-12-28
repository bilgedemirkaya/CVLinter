"""Sort a CV's text into fields with one Haiku call, checked by code.

The model only sorts: every name, title, line and bullet it returns must be
in the CV's text word for word (spacing and case aside), or code drops it.
Email, phone and links are found by pattern in code, not by the model.

The result is shaped like the Affinda document the rest of the app already
reads (see mapper.py), so the report, export, job match and pay work the
same whichever parser ran. See ROADMAP 6m.
"""

import logging
import re
import unicodedata
from datetime import date
from typing import Any

from pydantic import BaseModel

from app.parsing.extract import Extracted
from app.spend import record_spend

logger = logging.getLogger("cvlinter.structure_cv")

MODEL = "claude-haiku-5-5"
PROMPT_VERSION = "structure-cv/v5"  # cache key: bump when prompt OR checks change
MAX_TEXT_CHARS = 20_000  # a long CV is ~8k; this bounds a pasted novel


class CVJob(BaseModel):
    title: str
    employer: str
    start: str  # "YYYY-MM", "YYYY", or "" if the CV gives none
    end: str  # same, or "Present"
    bullets: list[str]


class CVEducation(BaseModel):
    line: str  # the entry as written, minus its dates
    institution: str
    degree: str
    field: str
    start: str
    end: str


class CVProject(BaseModel):
    name: str
    bullets: list[str]


class CVStructure(BaseModel):
    """The model's output schema. No defaults: the model skips optional
    fields at random (seen in job match, 2026-12-27)."""

    name: str
    location: str  # as written, e.g. "London, UK"
    city: str
    country_code: str  # ISO 3166 alpha-2, "" if unknown
    summary: str
    jobs: list[CVJob]
    education: list[CVEducation]
    projects: list[CVProject]
    skills: list[str]  # items from the CV's own skills section
    tools_mentioned: list[str]  # tools named anywhere else, e.g. in bullets


SYSTEM_PROMPT = """You sort the text of a software engineer's CV into fields.

Copy text exactly as the CV writes it. Never reword, fix, shorten, merge or
invent anything: a value that isn't in the CV word for word is thrown away.
Use "" or [] for anything the CV doesn't have.

- name: the candidate's full name.
- location: where they live, as written ("London, UK"). city: the city.
  country_code: its ISO 3166 two-letter code.
- summary: the summary or profile paragraph, if there is one.
- jobs: every job, most recent first. title and employer as written.
  The title is the role ("Software Engineer"), never the kind of contract
  ("Full Time", "Internship" alone is fine). Use "" if the CV gives none.
  start and end as "YYYY-MM" (or "YYYY" if the CV gives only a year);
  end is "Present" for a current job. bullets: each bullet or sentence
  under the job, one per item, without the bullet symbol.
- education: each entry. line: the entry's own words without its dates.
  institution (the school's name only, no city), degree (BSc, MS, ...),
  field (Computer Science), start, end.
- projects: each entry in a projects section, name as written, bullets as
  for jobs. A thesis or coursework listed under education stays there.
- skills: each item in the skills section, as written. Not skills you
  find elsewhere in the CV.
- tools_mentioned: every language, framework, tool or platform the CV
  names outside its skills section (in bullets, summary, projects), as
  written, each once.

Open-source contributions, volunteering and teaching go in jobs only if
the CV lists them as jobs."""


_WORD = re.compile(r"[a-z0-9]+")


def _norm(text: str) -> str:
    """For checking "is this in the CV": ligatures unfolded, accents, spacing
    and case ignored. PDF text wraps lines mid-sentence, so a bullet in the
    file is the same words with different breaks. Accents go because "İ"
    lowercases to two characters and broke Turkish names (2026-12-27)."""
    decomposed = unicodedata.normalize("NFKD", text)
    plain = "".join(c for c in decomposed if not unicodedata.combining(c))
    # words only: PDFs put arrows and curly quotes where the model writes
    # none or straight ones (a curly apostrophe, an arrow glyph mid-bullet, 2026-12-27)
    return " ".join(_WORD.findall(plain.lower()))


_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_PHONE = re.compile(r"\+?\d[\d\s().-]{7,}\d")
_LINK = re.compile(
    r"(?:https?://)?(?:www\.)?(?:linkedin\.com|github\.com|gitlab\.com)/[\w./-]+"
    r"|https?://[\w.-]+\.[a-z]{2,}(?:/[\w./-]*)?",
    re.IGNORECASE,
)
# 9 to 15 digits: fewer is a date range ("2019 - 2021"), more is a list
_PHONE_DIGITS = range(9, 16)


def _phones(text: str) -> list[str]:
    found = (m.strip() for m in _PHONE.findall(text))
    return list(
        dict.fromkeys(p for p in found if sum(c.isdigit() for c in p) in _PHONE_DIGITS)
    )


# A contract type the model took for a job title ("Full Time", 2026-12-27)
_CONTRACT = re.compile(
    r"(full[- ]?time|part[- ]?time|contract|freelance|permanent|temporary)",
    re.IGNORECASE,
)

# Common names that aren't ISO codes ("UK" came back for every UK CV)
_COUNTRY_ALIASES = {"UK": "GB", "EN": "GB"}

_DATE = re.compile(r"^(\d{4})(?:-(\d{2}))?$")


def _checked_date(value: str, cv_text: str) -> str | None:
    """A date the model read, kept only if its year is in the CV."""
    value = value.strip()
    if value.lower() == "present":
        return "Present"
    match = _DATE.match(value)
    if not match or match.group(1) not in cv_text:
        return None
    month = match.group(2)
    if month and not 1 <= int(month) <= 12:
        return match.group(1)
    return value


def _months(start: str | None, end: str | None) -> tuple[int, int] | None:
    """A job's span as (first, last) month numbers, for the total."""
    if not start or start == "Present":
        return None

    def number(value: str, ending: bool) -> int:
        if value == "Present":
            today = date.today()
            return today.year * 12 + today.month
        year, _, month = value.partition("-")
        return int(year) * 12 + (int(month) if month else (12 if ending else 1))

    first, last = number(start, False), number(end or start, True)
    return (first, last) if last >= first else None


def total_years(spans: list[tuple[int, int]]) -> float | None:
    """Years worked, overlapping jobs counted once."""
    if not spans:
        return None
    months = 0
    current_start, current_end = None, None
    for first, last in sorted(spans):
        if current_end is None or first > current_end + 1:
            if current_end is not None and current_start is not None:
                months += current_end - current_start + 1
            current_start, current_end = first, last
        else:
            current_end = max(current_end, last)
    if current_start is not None and current_end is not None:
        months += current_end - current_start + 1
    return round(months / 12, 1)


def _kept(value: str, normed_cv: str) -> str | None:
    value = " ".join(value.split())
    words = _norm(value)
    return value if words and f" {words} " in normed_cv else None


def _wrap(value: Any) -> dict[str, Any]:
    """An Affinda-style annotation: what mapper.py unwraps."""
    raw = value if isinstance(value, str) else None
    return {"raw": raw, "parsed": value}


def _dates(start: str | None, end: str | None) -> dict[str, Any]:
    return {
        "startDate": start,
        "endDate": None if end == "Present" else end,
        "isCurrent": end == "Present",
    }


def build_document(extracted: Extracted, cv: CVStructure) -> dict[str, Any]:
    """The CV as an Affinda-shaped document, keeping only what the text
    backs up. Counts what it drops, for the side-by-side comparison."""
    # padded, so a whole-word check is a substring test: "Java" is not in
    # "JavaScript"
    normed_cv = f" {_norm(extracted.text)} "
    dropped = 0

    def keep(value: str) -> str | None:
        nonlocal dropped
        kept = _kept(value, normed_cv)
        if value.strip() and kept is None:
            dropped += 1
        return kept

    jobs, spans = [], []
    for job in cv.jobs:
        start, end = (
            _checked_date(job.start, extracted.text),
            _checked_date(job.end, extracted.text),
        )
        bullets = [b for b in (keep(x) for x in job.bullets) if b]
        title, employer = keep(job.title), keep(job.employer)
        if title and _CONTRACT.fullmatch(title):
            title = None
        if not (title or employer or bullets):
            continue
        if span := _months(start, end):
            spans.append(span)
        jobs.append(
            {
                "raw": " ".join(filter(None, [title, employer, *bullets])),
                "parsed": {
                    "jobTitle": title,
                    "organization": employer,
                    "dates": _dates(start, end),
                    "jobDescription": "\n".join(bullets),
                },
            }
        )

    education = []
    for entry in cv.education:
        line = keep(entry.line)
        institution = keep(entry.institution)
        if not (line or institution):
            continue
        field = keep(entry.field)
        education.append(
            {
                "raw": line,
                "parsed": {
                    "organization": institution,
                    "accreditation": keep(entry.degree),
                    "educationMajor": [field] if field else [],
                    "dates": _dates(
                        _checked_date(entry.start, extracted.text),
                        _checked_date(entry.end, extracted.text),
                    ),
                },
            }
        )

    projects = []
    for project in cv.projects:
        name = keep(project.name)
        bullets = [b for b in (keep(x) for x in project.bullets) if b]
        if not (name or bullets):
            continue
        projects.append(
            {
                "raw": " ".join(filter(None, [name, *bullets])),
                "parsed": {
                    "projectTitle": name,
                    "projectDescription": "\n".join(bullets),
                },
            }
        )

    location = keep(cv.location)
    city = keep(cv.city)
    code = cv.country_code.strip().upper()
    code = _COUNTRY_ALIASES.get(code, code)
    if dropped:
        logger.info("structure_cv dropped=%d", dropped)  # a count, never the text

    data: dict[str, Any] = {
        "rawText": extracted.text,
        "candidateName": _wrap(keep(cv.name)),
        "email": [_wrap(e) for e in dict.fromkeys(_EMAIL.findall(extracted.text))],
        "phoneNumber": [_wrap(p) for p in _phones(extracted.text)][:1],
        "website": [_wrap(w) for w in dict.fromkeys(_LINK.findall(extracted.text))],
        "location": {
            "raw": location,
            "parsed": {
                "formatted": location,
                "city": city,
                "countryCode": code if re.fullmatch(r"[A-Z]{2}", code) else None,
            },
        }
        if location
        else None,
        "summary": _wrap(keep(cv.summary)) if cv.summary.strip() else None,
        "workExperience": jobs,
        "education": education,
        "project": projects,
        # the skills section first, then tools named elsewhere: the skill
        # rules compare the two, as they did with Affinda's skill list
        "skill": [
            {"raw": s, "parsed": {"name": s, "isSoftware": True}}
            for s in dict.fromkeys(
                k for k in (keep(x) for x in [*cv.skills, *cv.tools_mentioned]) if k
            )
        ],
        "totalYearsExperience": total_years(spans),
    }
    return {
        "data": data,
        "meta": {
            "pages": [{"width": w} for w in extracted.page_widths],
            "isOcrd": False,
        },
    }


def classify(text: str) -> CVStructure:
    import anthropic

    client = anthropic.Anthropic()
    response = client.messages.parse(
        model=MODEL,
        max_tokens=16000,  # thinking counts toward it
        output_config={"effort": "medium"},
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": text[:MAX_TEXT_CHARS]}],
        output_format=CVStructure,
    )
    # counted toward the day's limit, but never paused by it: an upload
    # must always get a report
    record_spend(response.usage)
    if response.parsed_output is None:
        raise ValueError(f"no parsed output (stop_reason={response.stop_reason})")
    return response.parsed_output

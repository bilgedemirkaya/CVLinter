import re
from collections.abc import Sequence
from functools import cache
from typing import Any, Literal

from pydantic import BaseModel

Severity = Literal["error", "warning", "info"]


class ContactInfo(BaseModel):
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    websites: list[str] = []


_CREDIT_TITLE = re.compile(r"\b(contributor|maintainer)\b", re.IGNORECASE)


class WorkExperience(BaseModel):
    employer: str | None = None
    title: str | None = None
    start_date: str | None = None
    end_date: str | None = None  # "Present" for current roles
    bullets: list[str] = []

    @property
    def is_open_source_credit(self) -> bool:
        """An open-source credit the parser filed as a job ("Contributor,
        scrcpy"). Undated, often no bullets, and its lines describe the
        project, not the candidate's duties: job rules don't apply. One CV
        got 13 job findings from these (2026-12-27)."""
        return bool(self.title and _CREDIT_TITLE.search(self.title))


class Education(BaseModel):
    institution: str | None = None
    degree: str | None = None
    field_of_study: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    # The entry exactly as the candidate wrote it, minus the dates (which the
    # template sets on the right). Affinda splits degree and major into
    # fragments, and gluing those back together reworded 46 of 80 corpus
    # entries ("Physics, Physics", "Engineering, Computer").
    line: str | None = None

    def is_fragment(self) -> bool:
        """No institution and no dates: text the parser lifted from somewhere
        else in the CV ("Camps", "Pathology", a degree named in the summary),
        not an education entry the candidate wrote. 8 of 80 corpus entries."""
        return not self.institution and not self.start_date and not self.end_date


class Project(BaseModel):
    name: str | None = None
    description: str | None = None  # if it's a one-liner
    bullets: list[str] = []  # if it's bulleted like an experience entry
    url: str | None = None  # GitHub / PyPI / live link
    start_date: str | None = None
    end_date: str | None = None


class SkillCategory(BaseModel):
    category: str | None = None  # "Languages", "Frontend", "ML & Data"
    skills: list[str] = []


class OriginalSection(BaseModel):
    """A section of the CV as the parser originally extracted it (raw text)."""

    title: str  # "Summary", "Experience", ...
    blocks: list[str] = []  # one block per entry, in CV order


class QuickFix(BaseModel):
    """A one-click change for problems with exactly one right answer: a
    typo's correction, or a leading "I" dropped. Replace the first `find`
    in the line with `replace`. Never anything that could change what the
    line claims."""

    find: str
    replace: str


class Finding(BaseModel):
    """A finding about the CV, for highlighting in the preview.

    One engine, two lanes: parse-lane findings are likely mis-parses
    (parseability) and feed the parse score; content-lane findings are lint
    suggestions about substance (Phase 2) and never touch the score. Same
    type, same rendering pipeline, same telemetry path — `lane` is the only
    difference.
    """

    lane: Literal["parse", "content"] = "parse"
    # Which check produced this, e.g. "weak-opener". Always set, and always a
    # key in app.rules.CATALOG (pinned by tests/test_rules.py) — that's what
    # lets the report show a fix pattern and telemetry count by rule.
    rule: str
    field_path: str  # e.g. "work_experience[0].employer"
    severity: Severity
    detected_value: str  # what Affinda pulled
    message: str  # user-facing: what likely went wrong
    # Scoring input: whether this signal concerns one item of its section
    # (one role of five) or the section as a whole.
    affects_single_item: bool = False
    # From the rule catalog (app/rules.py), not from this CV: what a good
    # version of this line looks like. The catalog also ranks rules by fix
    # order, but that stays in the catalog (it orders the public list on
    # /guide); no consumer needs it per finding.
    fix_hint: str | None = None
    quick_fix: QuickFix | None = None


class Deduction(BaseModel):
    """One signal's effect on a section score — the score stays traceable."""

    field_path: str
    severity: Severity
    points: int  # deducted from the section's 100
    message: str


class SectionScore(BaseModel):
    section: str  # "contact" | "experience" | "education" | "skills" | "projects"
    score: int  # 0-100
    grade: str  # A / B / C / D / F
    weight: float  # share of the overall score (present sections sum to 1)
    deductions: list[Deduction] = []


class ParseScore(BaseModel):
    overall: int  # 0-100, weighted mean of section scores
    grade: str
    sections: list[SectionScore]
    advisories: list[str] = []  # genuine absences: noted, never penalized
    method_version: str  # bump when weights/points change; /guide matches


class ApprovedFix(BaseModel):
    """One edit the user made in the preview (original -> revised).

    `where` is part of the key, not decoration. Two roles can carry the same
    title text ("Software Engineer" at two employers), so matching on the
    text alone rewrote both: editing one role's title silently changed the
    other's. Confirmed live 2026-09-02. Empty means unscoped, which is what
    a fix made before this existed looks like.
    """

    original: str
    revised: str
    where: str = ""


class ExportRequest(BaseModel):
    """POST /export body: the parsed CV plus the user's approved fixes.

    `cv.raw` should be included — the skills section renders from the raw
    text of the user's own CV, never the normalized skill list."""

    cv: "ParseResponse"
    fixes: list[ApprovedFix] = []
    # Section order chosen in the preview ("summary", "skills", ...);
    # unknown names are ignored, unmentioned sections keep the classic order.
    section_order: list[str] = []
    # Bullets moved per entry (role or project label -> original bullet texts
    # in the wanted order), from job match tailoring. Same semantics as
    # section_order: unmentioned bullets keep their order after these.
    bullet_order: dict[str, list[str]] = {}


# Headings that indicate a section exists in the CV text even when the
# structured parse came back empty — the difference between "the parser
# choked on this section" and "the CV genuinely doesn't have one". Written
# here in caps; heading_spans() matches Title Case too.
SECTION_HEADING_MARKERS = {
    "experience": ("EXPERIENCE", "EMPLOYMENT", "WORK HISTORY"),
    "education": ("EDUCATION", "ACADEMIC"),
    "skills": ("SKILLS", "TECHNOLOGIES", "TECH STACK"),
    "projects": ("PROJECTS", "SIDE PROJECTS", "PERSONAL PROJECTS"),
}

# What disqualifies a capitalized word from being a heading. The extraction
# collapses the source layout's line breaks, so a heading sits mid-line
# ("... September 2019 Skills Languages: ..."), and "starts a line" is not
# available to us. Case alone doesn't settle it either: real CVs write
# headings in Title Case as often as caps (in our corpus, more often). So the
# shape decides. What follows a heading is the start of a section, which is
# never a lowercase word ("TAV Technologies in Istanbul") and never a comma
# or a period ("Acme Technologies, Krakow" / "at Acme Technologies. Built").
_NOT_A_HEADING = r"(?!\s*[a-z])(?!\s*[,.;])"


@cache
def _heading_pattern(heading: str, allow_colon: bool) -> re.Pattern[str]:
    words = r"\s+".join(f"(?:{w}|{w.capitalize()})" for w in heading.split())
    # a trailing "s" so "Experiences" reads as the Experience heading
    label = "" if allow_colon else "(?!:)"
    return re.compile(rf"\b{words}s?\b{_NOT_A_HEADING}{label}")


def heading_spans(
    raw_text: str,
    headings: Sequence[str],
    *,
    allow_colon: bool = True,
) -> list[tuple[int, int]]:
    """Where each of these headings occurs, earliest first, as (start, end).

    `allow_colon=False` rejects a match followed by a colon. Looking for
    where a section STARTS, "Skills:" is a heading; looking for what ENDS
    the skills section, "Languages:" is a category label inside it, not the
    start of a languages section.
    """
    spans = [
        m.span()
        for heading in headings
        for m in _heading_pattern(heading, allow_colon).finditer(raw_text)
    ]
    return sorted(spans)


Level = Literal["junior", "mid", "senior", "staff"]
TargetRole = Literal["frontend", "backend", "fullstack", "mobile", "ml", "devops"]


class Profile(BaseModel):
    """What the candidate told us before the report: their level and the
    kind of role they're applying for. Both optional; unset means the
    report judges the CV without either."""

    level: Level | None = None
    role: TargetRole | None = None


class PayInputs(BaseModel):
    """What the report's pay check starts from, as read from the CV. The
    estimate itself runs in the browser, so pay the user types never
    reaches the server."""

    years_experience: float | None = None
    country_code: str | None = None  # ISO 3166 alpha-2, e.g. "GB"
    city: str | None = None


# which parser read the uploaded file
Reader = Literal["affinda", "own"]


class ParseResponse(BaseModel):
    contact: ContactInfo
    summary: str | None = None
    work_experience: list[WorkExperience] = []
    education: list[Education] = []
    projects: list[Project] = []
    skill_categories: list[SkillCategory] = []
    skills_flat: list[str] = []  # all skills flattened, for keyword matching
    original_sections: list[OriginalSection] = []  # left column of the preview
    findings: list[Finding] = []  # both lanes; see Finding.lane
    pay_inputs: PayInputs = PayInputs()
    score: ParseScore | None = None  # computed from parse-lane findings
    # which parser read the file: Affinda, or our own backup reader when
    # Affinda was unavailable. The read score means less on the backup.
    reader: Reader = "affinda"
    raw: dict[str, Any] = {}

    def raw_text_has_section(self, section: str) -> bool:
        """Does the raw extracted text show a heading for this section?"""
        raw_text = (self.raw.get("data") or {}).get("rawText") or ""
        return bool(heading_spans(raw_text, SECTION_HEADING_MARKERS.get(section, ())))


# --- request bodies -----------------------------------------------------------
# The CV travels with every request because nothing is stored server side.


class FlagRequest(BaseModel):
    """A user saying one problem was wrong: the check's id and the reader,
    never the line it was on."""

    rule: str
    reader: Reader


class RecheckRequest(BaseModel):
    result: ParseResponse
    profile: Profile


class LintLineRequest(BaseModel):
    text: str
    kind: Literal["bullet", "summary"]
    # the CV's skills, so a listed tool isn't called a typo
    skills: list[str]


class MatchRequest(BaseModel):
    jd_text: str
    result: ParseResponse
    # the user's edits so far, so "calculate again" compares the CV as fixed
    fixes: list[ApprovedFix] = []


class FeedbackRequest(BaseModel):
    name: str
    email: str
    message: str
    # Bots fill hidden fields; humans don't. Cheaper and kinder than a
    # captcha, and it never blocks a real person.
    trap: str = ""

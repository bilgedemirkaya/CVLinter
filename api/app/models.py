from typing import Any, Literal

from pydantic import BaseModel

Severity = Literal["error", "warning", "info"]


class ContactInfo(BaseModel):
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    websites: list[str] = []


class WorkExperience(BaseModel):
    employer: str | None = None
    title: str | None = None
    start_date: str | None = None
    end_date: str | None = None  # "Present" for current roles
    bullets: list[str] = []


class Education(BaseModel):
    institution: str | None = None
    degree: str | None = None
    field_of_study: str | None = None
    start_date: str | None = None
    end_date: str | None = None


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


class Finding(BaseModel):
    """A finding about the CV, for highlighting in the preview.

    One engine, two lanes: parse-lane findings are likely mis-parses
    (parseability) and feed the parse score; content-lane findings are lint
    suggestions about substance (Phase 2) and never touch the score. Same
    type, same rendering pipeline, same telemetry path — `lane` is the only
    difference.
    """

    lane: Literal["parse", "content"] = "parse"
    rule: str | None = None  # rule id, e.g. "weak-opener" — for grouping/telemetry
    field_path: str  # e.g. "work_experience[0].employer"
    severity: Severity
    detected_value: str  # what Affinda pulled
    message: str  # user-facing: what likely went wrong
    why_it_matters: str  # why an ATS handling this poorly hurts them
    # Scoring inputs: whether this signal concerns one item of its section
    # (one role of five) or the section as a whole, and the parser's own
    # confidence when that's what triggered the signal.
    affects_single_item: bool = False
    confidence: float | None = None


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
    method_version: str  # bump when weights/points change; methodology page matches


class RevisionRequest(BaseModel):
    """POST /revise body: one flagged bullet plus the user's answers to the
    rule's follow-up questions. Nothing is stored."""

    rule: str
    bullet: str
    answers: list[str] = []
    role_label: str = ""


class ApprovedFix(BaseModel):
    """One user-approved change from the fix flow (original -> revised)."""

    original: str
    revised: str


class ExportRequest(BaseModel):
    """POST /export body: the parsed CV plus the user's approved fixes.

    `cv.raw` should be included — the skills section renders from the raw
    text of the user's own CV, never the normalized skill list."""

    cv: "ParseResponse"
    fixes: list[ApprovedFix] = []
    # Section order chosen in the preview ("summary", "skills", ...);
    # unknown names are ignored, unmentioned sections keep the classic order.
    section_order: list[str] = []


class MatchRequest(BaseModel):
    """POST /match body: a job description plus the already-parsed CV.

    The CV comes back from the client because nothing is stored server-side —
    the parse lives in the user's session only."""

    jd_text: str
    cv: "ParseResponse"


# Headings that indicate a section exists in the CV text even when the
# structured parse came back empty — the difference between "the parser
# choked on this section" and "the CV genuinely doesn't have one".
# Matched case-sensitively: CV section headings are conventionally uppercase,
# and lowercase matching would false-positive on prose ("5 years of experience").
SECTION_HEADING_MARKERS = {
    "experience": ("EXPERIENCE", "EMPLOYMENT", "WORK HISTORY"),
    "education": ("EDUCATION", "ACADEMIC"),
    "skills": ("SKILLS", "TECHNOLOGIES", "TECH STACK"),
}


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
    score: ParseScore | None = None  # computed from parse-lane findings
    raw: dict[str, Any] = {}

    def raw_text_has_section(self, section: str) -> bool:
        """Does the raw extracted text show a heading for this section?"""
        raw_text = (self.raw.get("data") or {}).get("rawText") or ""
        return any(m in raw_text for m in SECTION_HEADING_MARKERS.get(section, ()))

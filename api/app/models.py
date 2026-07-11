from typing import Any, Literal

from pydantic import BaseModel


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


class ParseSignal(BaseModel):
    """A detected likely mis-parse, for red highlighting in the preview."""

    field_path: str  # e.g. "work_experience[0].employer"
    severity: Literal["error", "warning", "info"]
    detected_value: str  # what Affinda pulled
    message: str  # user-facing: what likely went wrong
    why_it_matters: str  # why an ATS handling this poorly hurts them


class ParseResponse(BaseModel):
    contact: ContactInfo
    summary: str | None = None
    work_experience: list[WorkExperience] = []
    education: list[Education] = []
    projects: list[Project] = []
    skill_categories: list[SkillCategory] = []
    skills_flat: list[str] = []  # all skills flattened, for keyword matching
    original_sections: list[OriginalSection] = []  # left column of the preview
    parse_signals: list[ParseSignal] = []  # populated by parse-signal detection
    raw: dict[str, Any] = {}

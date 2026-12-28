"""What the model returns (classifications) and what /match returns (the
resolved, checked result).
"""

from typing import Literal

from pydantic import BaseModel, Field

from app.match.prompt import PROMPT_VERSION

LineKind = Literal["work", "skill", "summary"]


MatchStatus = Literal["have", "listed", "close", "missing"]


class CVLine(BaseModel):
    """One citable line of the CV. `kind` decides what citing it can prove:
    only work lines (jobs and projects) show that someone did the thing."""

    index: int
    kind: LineKind
    where: str  # "Chess.com", "Project: VisProbe", "skills", "summary"
    text: str
    # Where the line lives, for tailoring: the entry label fixes and bullet
    # order are keyed by, and the bullet's full original text. Never sent to
    # the model or the client.
    entry: str | None = Field(default=None, exclude=True)
    bullet: str | None = Field(default=None, exclude=True)


class AskClassification(BaseModel):
    """The model's output schema: classification and citations only."""

    ask: str  # what the job asks for, in plain words
    required: bool  # must-have, as opposed to nice to have
    status: MatchStatus
    line_indices: list[int]
    similar: str  # for "close": what the candidate did instead, else ""
    note: str  # what was found, never advice to add words
    # one thing to do to get stronger on this ask; "" for "have"
    next_step: str
    # listed/missing: a work line about related work where they may have
    # done it, for "did you use it here?"
    could_show_in: list[int]
    # tool, language or product names in the ask, as the post writes them;
    # code looks for them in the work lines (see _named_in_work)
    terms: list[str]
    either_is_enough: bool  # "Terraform or Terragrunt"


PayPeriod = Literal["year", "month", "day", "hour"]


class PostedPay(BaseModel):
    """Pay the job post states, if it states any. Checked against the post
    text in code before it's shown."""

    stated: bool
    low: float
    high: float
    currency: str  # ISO code, e.g. "GBP"
    period: PayPeriod


JobLevel = Literal["junior", "mid", "senior", "staff", ""]


class JobPlace(BaseModel):
    """Where the job is and how senior, for a typical pay range when the
    post states none. Checked against the post in code."""

    country_code: str  # ISO 3166 alpha-2, e.g. "DE"; "" if unknown
    city: str
    years_asked: int | None  # minimum years the post states, if any
    level: JobLevel  # from the title, "" if it gives none
    title: str  # the job's title as the post writes it


class FieldChange(BaseModel):
    """Whether the job is a different line of work from the CV's, not just
    a different stack: backend engineering to AI safety research is one,
    React to Vue is not."""

    is_change: bool
    from_field: str  # the CV's line of work, in a few plain words
    to_field: str  # the job's line of work, in a few plain words


class MatchClassifications(BaseModel):
    asks: list[AskClassification]
    field_change: FieldChange
    # No defaults: the model skips optional fields at random, which dropped
    # the job's place (title, city) on some calls (seen 2026-12-27).
    posted_pay: PostedPay
    place: JobPlace


class MatchedAsk(BaseModel):
    """One row of the table, citations resolved for display."""

    ask: str
    required: bool
    status: MatchStatus
    lines: list[CVLine]
    similar: str | None
    note: str
    next_step: str | None  # None when they already have it
    # the work line the model thinks may show it, for tailoring only
    could_show_in: CVLine | None = Field(default=None, exclude=True)
    # the ask's names no work line contains, for "Used X here?"
    unshown: list[str] = Field(default=[], exclude=True)


TailorKind = Literal["move-up", "cut", "ask"]


class TailorStep(BaseModel):
    """One change to aim the CV at this job. None of them adds words:
    reordering and cutting use the CV's own lines, and "ask" points at a
    line for the user to edit themselves."""

    kind: TailorKind
    where: str  # entry label, as fixes and bullet_order key it
    title: str
    reason: str
    order: list[str] = []  # move-up: original bullet texts, new order
    source: str | None = None  # the line it's about (move-up: the new first)


class TitleCheck(BaseModel):
    """Your latest title next to the job's, when recruiter tools that filter
    on the latest title could leave you out."""

    cv_title: str
    job_title: str
    reason: str


class JobFacts(BaseModel):
    """What the post says about the job itself, checked against its text."""

    country_code: str | None = None
    city: str | None = None
    us_state: str | None = None  # two-letter code, only for US jobs
    years: int | None = None  # stated, or implied by the title's level
    title: str | None = None  # the job's title, as the post writes it
    level: str = ""  # from the title: junior, mid, senior, staff
    work_mode: str | None = None  # "Remote", "Hybrid, 3 days a week in office"


class JDMatchResult(BaseModel):
    asks: list[MatchedAsk]
    have: int
    listed: int
    close: int
    missing: int
    # how ready the CV looks for this job, 0 to 10, worked out from the
    # table (see readiness()), never by the model
    readiness: int
    posted_pay: PostedPay | None = None
    tailoring: list[TailorStep] = []
    job: JobFacts = JobFacts()
    title_check: TitleCheck | None = None
    field_change: FieldChange | None = None  # only when it is one
    method_version: str = PROMPT_VERSION

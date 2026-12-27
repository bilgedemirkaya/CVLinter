"""Job description match: paste a job post, see each thing it asks for next
to what your CV shows.

Every ask lands in one of four groups, and each group has to be backed by
the candidate's own lines, checked in code rather than trusted from the
model:

- have: a line from their work or projects shows it (cited)
- listed: only their skills list or summary names it (cited)
- close: a cited line of their work shows something similar (they ask
  for AWS, the bullet says Google Cloud). The similar thing is named only
  when that line actually contains it
- missing: nothing in the CV supports it

Design, as in llm_lint: one structured Haiku call per (job post, CV) pair,
medium effort, cached by content hash + prompt version. The output schema
classifies and cites. It has no field for suggested wording or keywords, so
the match can show a gap but can't paper over it.

Unlike the lint lane this IS the feature, so failures surface as errors
instead of degrading silently. Rebuilt 2026-12-24 from the version removed
on 2026-08-02 (see ROADMAP Phase 3). Explained on /guide.
"""

import asyncio
import hashlib
import json
import logging
import os
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from app.models import ApprovedFix, ParseResponse
from app.services.content_lint import skills_section_items
from app.services.disk_cache import disk_cache_enabled
from app.services.profile_lint import ALSO_ON_TARGET, roles_named
from app.services.text_match import (
    fix_map,
    project_label,
    revision_for,
    role_label,
    without_bold,
)

logger = logging.getLogger("cvlinter.jd_match")

MODEL = "claude-haiku-5-5"
MATCH_TIMEOUT_SECONDS = 90.0
PROMPT_VERSION = (
    "jd-match/v16"  # cache key: bump when prompt OR post-processing changes
)
MAX_ASKS = 15
MAX_NOTE_CHARS = 140
MAX_STEP_CHARS = 180
MAX_LINE_CHARS = 300  # per CV line, keeps the call bounded on huge CVs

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


class JobContact(BaseModel):
    """A person the post names, such as the hiring manager. Kept only when
    the full name is in the post."""

    name: str
    role: str  # "hiring manager", "recruiter", or "" when the post doesn't say


class JobPlace(BaseModel):
    """Where the job is and how senior, for a typical pay range when the
    post states none. Checked against the post in code."""

    company: str
    country_code: str  # ISO 3166 alpha-2, e.g. "DE"; "" if unknown
    city: str
    years_asked: int | None  # minimum years the post states, if any
    level: JobLevel  # from the title, "" if it gives none
    title: str  # the job's title as the post writes it


class MatchClassifications(BaseModel):
    asks: list[AskClassification]
    # No defaults: the model skips optional fields at random, which dropped
    # the job's place (title, city) on some calls (seen 2026-12-27).
    posted_pay: PostedPay
    contacts: list[JobContact]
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


ReadinessLabel = Literal["mismatch", "stretch", "apply"]


class Readiness(BaseModel):
    """How ready the CV looks for this job, 0 to 10, worked out from the
    table (see readiness()), never by the model."""

    score: int
    label: ReadinessLabel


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

    company: str | None = None
    country_code: str | None = None
    city: str | None = None
    years: int | None = None  # stated, or implied by the title's level
    contacts: list[JobContact] = []
    emails: list[str] = []
    title: str | None = None  # the job's title, as the post writes it
    level: str = ""  # from the title: junior, mid, senior, staff
    work_mode: str | None = None  # "Remote", "Hybrid, 3 days a week in office"


class JDMatchResult(BaseModel):
    asks: list[MatchedAsk]
    have: int
    listed: int
    close: int
    missing: int
    readiness: Readiness
    posted_pay: PostedPay | None = None
    tailoring: list[TailorStep] = []
    job: JobFacts = JobFacts()
    title_check: TitleCheck | None = None
    method_version: str = PROMPT_VERSION


# When the code moves an ask to a lower group than the model chose, the
# model's note describes the claim that failed, so it's replaced.
_DOWNGRADE_NOTES: dict[MatchStatus, str] = {
    "listed": "Named in your skills or summary, but no work line shows it.",
    "missing": "Nothing in your CV clearly shows it.",
}


# A step that talks about writing is CV advice in disguise ("add your years
# to the CV summary", seen live 2026-12-26). Those are dropped.
_WRITING_ADVICE = re.compile(
    r"\b(cv|resume|summary|bullet|work experience|describe|document|"
    r"write|mention|highlight|list)\b",
    re.IGNORECASE,
)


# Named course sites and certificates read as ads, and the guide promises
# steps to take, never places to buy them.
_PROVIDER = re.compile(
    r"\b(coursera|udemy|edx|udacity|pluralsight|linkedin learning|youtube|"
    r"freecodecamp|codecademy|leetcode)\b",
    re.IGNORECASE,
)


def _plain(text: str) -> str:
    """The model's text with em dashes turned into commas (UI copy rule)."""
    return text.strip().replace(" \u2014 ", ", ").replace("\u2014", ",")


def _next_step(ask: AskClassification, status: MatchStatus) -> str | None:
    """Career advice for asks they don't fully have: actions to take, never
    words to put in the CV. No step beats a generic one: "take a short
    course" was offered for a degree and for mentoring (2026-12-27)."""
    if status == "have":
        return None
    step = _plain(ask.next_step)[:MAX_STEP_CHARS]
    if not step or _WRITING_ADVICE.search(step) or _PROVIDER.search(step):
        return None
    return step


class JDMatchError(Exception):
    """The match couldn't run; the endpoint turns this into an HTTP error."""


SYSTEM_PROMPT = """You compare a software engineer's CV with a job post.

Input: the job post, and the CV as numbered lines. Each line has a kind:
"work" (something they did in a job or project), "skill" (an entry in their
skills list), or "summary". The timeline gives each job's dates and their
total years of experience.

1. List what the job asks for: specific tools, kinds of experience, and
   things they'd be doing. Skip company blurb, benefits and legal text.
   Merge duplicates. One thing per ask: "Python and PyTorch" is two asks.
   At most 15, fewer is better than padded. Write each
   one in plain, short words, the way a person would say it. Mark it
   required unless the post says it's a plus, nice to have, or preferred.

2. Put each one in a group:
   - have: a work line shows them actually doing it. Cite those lines.
     Same meaning in other words counts ("built a CI/CD pipeline" shows
     "automated deployments"), but only when the work really shows it.
   - listed: only their skills list or summary names it. Cite those lines.
   - close: they did something similar enough to learn it fast, and a work
     line shows it (asked for AWS, they used Google Cloud; asked for React,
     they used Vue). Cite those lines, and put the similar thing they used
     in "similar", exactly as the CV writes it.
   - missing: nothing in the CV supports it. Cite nothing.
   For years of experience ("5+ years of backend work"), use the timeline:
   if their jobs add up to enough, it's have, citing a work line from the
   most relevant job.

   Before calling something listed or missing, check every work line for
   it by name. Cite the lines that most directly show each ask; don't cite
   one line for many asks unless it truly shows each of them.

   "terms": the tool, language or product names in the ask, exactly as
   the post writes them (["Kafka"], ["Terraform", "Terragrunt"]). Empty
   for asks with no names, like mentoring or a degree. "either_is_enough"
   is true when any one of them would do ("Terraform or Terragrunt").

Be strict: calling something a match when
it isn't hurts the candidate more than an honest gap.

"note" says what you found in at most 15 words. Plain everyday English, no
jargon.

3. "next_step": for listed, close and missing, one practical thing they
   could do to become a stronger candidate for this ask, in at most 20
   words. Things a person does: use it at work, build a small side project
   with it, contribute to an open source project that uses it, or take a
   course on it. Be specific to the ask ("Build a small API on AWS Lambda"
   beats "learn AWS"). For
   have, leave it "". Same style rules as "note". Never mention the CV,
   writing, describing or documenting anything.

4. "could_show_in": for listed and missing, the number of ONE work line
   where they may well have done it without saying so, because the line is
   about closely related work (asks for Kafka, a line about an event
   pipeline). Leave it empty when no line is a real candidate. For have and
   close, leave it empty.

5. "posted_pay": only if the post states pay, its low and high (the same
   number twice for a single figure), the ISO currency code, and whether
   it's per year, month, day or hour. If the post states no pay, stated is false
   and the rest is 0, "" and "year".

6. "contacts": people the post names by full name, such as a hiring
   manager or recruiter, with their role as the post gives it ("" if it
   doesn't). Copy each name exactly. Empty if none.

7. "place": the hiring company's name as the post writes it, the job's
   country as an ISO 3166 two-letter code (from the city if the post only
   names a city), the city, the minimum years of experience the post
   states (null if it states none), and the level its title gives
   (junior, mid, senior, staff for staff, principal or lead, "" if none),
   and the job's title exactly as the post writes it.
   Use "" for anything the post doesn't give."""


def jd_match_enabled() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def build_cv_lines(
    parsed: ParseResponse, fixes: list[ApprovedFix] | None = None
) -> list[CVLine]:
    """The CV as numbered lines for the model. With fixes, each line reads
    as the user edited it (deleted lines drop out), while `bullet` keeps the
    original text: tailoring keys on it, like the preview and the export."""
    lines: list[CVLine] = []
    overrides = fix_map(fixes or [])

    def shown(original: str, where: str) -> str:
        revised = revision_for(original, where, overrides)
        return original if revised is None else without_bold(revised)

    def add(
        kind: LineKind,
        where: str,
        text: str,
        entry: str | None = None,
        bullet: str | None = None,
    ) -> None:
        if text.strip():
            lines.append(
                CVLine(
                    index=len(lines),
                    kind=kind,
                    where=where,
                    text=text.strip()[:MAX_LINE_CHARS],
                    entry=entry,
                    bullet=bullet,
                )
            )

    if parsed.summary:
        add("summary", "summary", shown(parsed.summary, "summary"))
    for job in parsed.work_experience:
        where = job.employer or job.title or "work experience"
        entry = role_label(job.employer, job.title)
        for bullet in job.bullets:
            add("work", where, shown(bullet, entry), entry, bullet)
    for project in parsed.projects:
        where = f"Project: {project.name}" if project.name else "Projects"
        entry = project_label(project.name)
        if project.description:
            add("work", where, shown(project.description, entry), entry)
        for bullet in project.bullets:
            add("work", where, shown(bullet, entry), entry, bullet)
    # the skills section as written, not the parser's renamed or inferred
    # list ("Python (Programming Language)", "Water Supply")
    for item in skills_section_items(parsed.raw):
        add("skill", "skills", item)
    return lines


def cv_timeline(parsed: ParseResponse) -> dict:
    """Dates the model needs to judge "5+ years of X": each job's span and
    the total. Lines alone carry no dates, so without this every years ask
    came back missing (sample CV, 7.5 years, 2026-12-26)."""
    return {
        "total_years": parsed.pay_inputs.years_experience,
        "jobs": [
            {
                "where": job.employer or job.title or "work experience",
                "title": job.title,
                "dates": f"{job.start_date or '?'} to {job.end_date or '?'}",
            }
            for job in parsed.work_experience
        ],
    }


def _cache_path(jd_text: str, lines: list[CVLine], timeline: dict) -> Path:
    payload = [
        PROMPT_VERSION,
        MODEL,
        jd_text,
        [line.model_dump() for line in lines],
        timeline,
    ]
    key = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    cache_dir = Path(os.environ.get("PARSE_CACHE_DIR", ".cache")) / "jd"
    return cache_dir / f"{key}.json"


def _classify(
    jd_text: str, lines: list[CVLine], timeline: dict
) -> MatchClassifications:
    import anthropic

    client = anthropic.Anthropic()
    user_message = json.dumps(
        {
            "job_post": jd_text,
            "cv_lines": [line.model_dump() for line in lines],
            "timeline": timeline,
        }
    )
    response = client.messages.parse(
        model=MODEL,
        max_tokens=16000,  # thinking counts toward it
        output_config={"effort": "medium"},
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
        output_format=MatchClassifications,
    )
    if response.parsed_output is None:
        raise ValueError(f"no parsed output (stop_reason={response.stop_reason})")
    return response.parsed_output


def _status(ask: AskClassification, cited: list[CVLine]) -> MatchStatus:
    """What the citations can actually prove, whatever the model claimed.

    A claim the citations don't back is downgraded, never upgraded: "have"
    and "close" need a work line, which the row then shows; "listed" needs
    a skills or summary line.
    """
    work = any(line.kind == "work" for line in cited)
    if ask.status in ("have", "close") and work:
        return ask.status
    if any(line.kind != "work" for line in cited):
        return "listed"
    return "missing"


MIN_TERM_CHARS = 2  # "C" or "R" would match too much


def _named_in_work(
    terms: list[str], lines: list[CVLine]
) -> tuple[list[str], list[CVLine]]:
    """Which of the ask's names a work line contains word for word, and the
    lines that do. Short names (Go, AWS) must match their case."""
    found: list[str] = []
    proof: list[CVLine] = []
    for term in dict.fromkeys(t.strip() for t in terms):
        if len(term) < MIN_TERM_CHARS:
            continue
        pattern = re.compile(
            rf"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])",
            0 if len(term) <= 3 else re.IGNORECASE,
        )
        hits = [
            line for line in lines if line.kind == "work" and pattern.search(line.text)
        ]
        if hits:
            found.append(term)
            proof.extend(h for h in hits if h not in proof)
    return found, proof


def _similar(ask: AskClassification, cited: list[CVLine]) -> str | None:
    """The similar thing the candidate used, only if a cited work line
    actually says it. A name the CV doesn't contain is never shown."""
    similar = ask.similar.strip()
    if similar and any(
        similar.lower() in line.text.lower() for line in cited if line.kind == "work"
    ):
        return similar
    return None


# Readiness weights: what each group earns, and how much an ask counts.
# Published on /guide#job-match; change them together.
_EARNS: dict[MatchStatus, float] = {
    "have": 1.0,
    "close": 0.6,
    "listed": 0.4,
    "missing": 0.0,
}
_REQUIRED_WEIGHT = 2.0
_NICE_WEIGHT = 1.0


def readiness(rows: list[MatchedAsk]) -> Readiness:
    """0 to 10: the share of what the job asks for that the CV shows, with
    must-haves counting double. 0-3 mismatch, 4-6 stretch, 7-10 apply."""
    weights = [_REQUIRED_WEIGHT if r.required else _NICE_WEIGHT for r in rows]
    possible = sum(weights)
    earned = sum(w * _EARNS[r.status] for w, r in zip(weights, rows, strict=True))
    score = round(10 * earned / possible) if possible else 0
    label: ReadinessLabel = (
        "apply" if score >= 7 else "stretch" if score >= 4 else "mismatch"
    )
    return Readiness(score=score, label=label)


_AMOUNT = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*([kK])?")


def _amounts(text: str) -> set[float]:
    """Every number in the text, with "70k" read as 70000."""
    found = set()
    for digits, k in _AMOUNT.findall(text):
        try:
            value = float(digits.replace(",", ""))
        except ValueError:
            continue
        found.add(value * 1000 if k else value)
    return found


def checked_pay(pay: PostedPay, jd_text: str) -> PostedPay | None:
    """The model's reading of the post's pay, only if both numbers are
    really in the post. A figure the post doesn't contain is never shown."""
    if not pay.stated or pay.low <= 0 or pay.high < pay.low:
        return None
    if len(pay.currency) != 3:
        return None
    amounts = _amounts(jd_text)
    # "70k" in the post read as 70: the post's own figure is 70000
    if pay.low not in amounts and pay.low * 1000 in amounts:
        pay = pay.model_copy(update={"low": pay.low * 1000, "high": pay.high * 1000})
    if pay.low not in amounts or pay.high not in amounts:
        return None
    return pay.model_copy(update={"currency": pay.currency.upper()})


# Years a title implies when the post states none: the low end of the
# survey's bands, so the pay range matches the level.
LEVEL_YEARS: dict[str, int] = {"junior": 1, "mid": 3, "senior": 6, "staff": 10}
MAX_CONTACTS = 3
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def _states_years(years: int, jd_text: str) -> bool:
    return bool(re.search(rf"\b{years}\s*\+?\s*(?:years|yrs)", jd_text, re.IGNORECASE))


_HYBRID = re.compile(r"\bhybrid\b", re.I)
_REMOTE = re.compile(r"\b(fully |100% )?remote\b", re.I)
_NOT_REMOTE = re.compile(r"\b(not|no|non)[ -]remote\b", re.I)
_ON_SITE = re.compile(r"\b(on[- ]?site|in[- ]office|in the office)\b", re.I)
_OFFICE_DAYS = re.compile(r"\b([1-5])\s*(?:days?|x)\s*(?:a|per|/)\s*week\b", re.I)


def work_mode(jd_text: str) -> str | None:
    """Remote, hybrid or on-site, read from the post's own words by code.
    Hybrid wins: a hybrid post often also says "in office" or "remote"."""
    if _HYBRID.search(jd_text):
        days = _OFFICE_DAYS.search(jd_text)
        return f"Hybrid, {days.group(1)} days a week in office" if days else "Hybrid"
    if _REMOTE.search(jd_text) and not _NOT_REMOTE.search(jd_text):
        return "Remote"
    if _ON_SITE.search(jd_text):
        return "On-site"
    return None


_JUNIOR_TITLE = re.compile(r"\b(junior|jr|intern|graduate|trainee)\b", re.I)


def title_check(cv_title: str | None, job_title: str, level: str) -> TitleCheck | None:
    """Recruiter tools often filter on the latest title only. Flag the two
    misses that filter catches: a different kind of role (frontend title,
    backend job) and a junior title for a senior job. Generic titles name no
    kind of role and are never flagged."""
    if not cv_title or not job_title:
        return None
    job_roles = roles_named(job_title)
    on_target = set(job_roles)
    for role in job_roles:
        on_target |= ALSO_ON_TARGET.get(role, frozenset())
    cv_roles = roles_named(cv_title)
    if job_roles and cv_roles and not cv_roles & on_target:
        reason = "a different kind of role"
    elif level in ("senior", "staff") and _JUNIOR_TITLE.search(cv_title):
        reason = "a more junior title"
    else:
        return None
    return TitleCheck(cv_title=cv_title, job_title=job_title, reason=reason)


def job_facts(place: JobPlace, contacts: list[JobContact], jd_text: str) -> JobFacts:
    """The model's reading of the job, keeping only what the post really
    says: names and places must appear in it, years must be stated in it.
    Emails are found in the text by code, not by the model."""
    lowered = jd_text.lower()
    company = place.company.strip()
    title = " ".join(place.title.split())
    city = place.city.strip()
    code = place.country_code.strip().upper()
    if place.years_asked is not None and _states_years(place.years_asked, jd_text):
        years: int | None = place.years_asked
    else:
        years = LEVEL_YEARS.get(place.level)

    people: list[JobContact] = []
    for person in contacts:
        name = " ".join(person.name.split())
        # a full name, word for word from the post: a first name alone
        # can't be searched for, and a name not in the post is invented
        if len(name.split()) < 2 or len(name) > 60 or name not in jd_text:
            continue
        if any(p.name == name for p in people):
            continue
        people.append(JobContact(name=name, role=person.role.strip()[:40]))

    return JobFacts(
        company=company if company and company.lower() in lowered else None,
        country_code=code if re.fullmatch(r"[A-Z]{2}", code) else None,
        city=city if city and city.lower() in lowered else None,
        years=years,
        contacts=people[:MAX_CONTACTS],
        emails=list(dict.fromkeys(_EMAIL.findall(jd_text)))[:MAX_CONTACTS],
        title=title if title and title.lower() in lowered else None,
        level=place.level,
        work_mode=work_mode(jd_text),
    )


MAX_STEPS_PER_KIND = 2  # 11 steps on one CV was a to-do list, not advice
MIN_BULLETS_TO_CUT = 4


def _entry_bullets(lines: list[CVLine]) -> dict[str, list[str]]:
    """Each entry's bullets, in CV order."""
    entries: dict[str, list[str]] = {}
    for line in lines:
        if line.entry and line.bullet:
            entries.setdefault(line.entry, []).append(line.bullet)
    return entries


def tailoring_steps(rows: list[MatchedAsk], lines: list[CVLine]) -> list[TailorStep]:
    """Changes that aim the CV at this job without adding a word: matching
    bullets to the top of their entry, a bullet nothing asks for cut from a
    long entry, and "did you use it here?" for a gap a line may hide."""
    relevance: dict[str, float] = {}
    cited: set[str] = set()
    for row in rows:
        # a bullet we're about to ask about is no candidate for cutting
        if row.could_show_in and row.could_show_in.bullet:
            cited.add(row.could_show_in.bullet)
        for line in row.lines:
            if line.bullet:
                cited.add(line.bullet)
                if row.status in ("have", "close"):
                    weight = _REQUIRED_WEIGHT if row.required else _NICE_WEIGHT
                    relevance[line.bullet] = relevance.get(line.bullet, 0) + weight

    moves, cuts = [], []
    for entry, bullets in _entry_bullets(lines).items():
        ranked = sorted(
            (b for b in bullets if relevance.get(b)),
            key=lambda b: (-relevance[b], bullets.index(b)),
        )
        order = ranked + [b for b in bullets if b not in ranked]
        if order != bullets:
            moves.append(
                TailorStep(
                    kind="move-up",
                    where=entry,
                    title=f"Put this first under {entry}",
                    reason="Recruiters read the first bullets of each job most.",
                    order=order,
                    source=order[0],
                )
            )
        unused = [b for b in bullets if b not in cited]
        if len(bullets) >= MIN_BULLETS_TO_CUT and unused:
            cuts.append(
                TailorStep(
                    kind="cut",
                    where=entry,
                    title=f"Cut this from {entry}",
                    reason="Nothing this job asks for points at it, and a "
                    "shorter CV keeps the reader on what matters.",
                    source=unused[-1],
                )
            )

    asks = [
        TailorStep(
            kind="ask",
            where=row.could_show_in.entry,
            title=f"Used {' or '.join(row.unshown[:2])} here?",
            reason="If you did, say so in this line, in your own words. "
            "If you didn't, leave it.",
            source=row.could_show_in.bullet,
        )
        for row in rows
        # only for named tools: "Used collaborate on design decisions here?"
        # isn't a question anyone can answer with a yes (seen 2026-12-27)
        if row.unshown
        and row.could_show_in
        and row.could_show_in.entry
        and row.could_show_in.bullet
    ]
    # entries come in CV order, so the first ones are the most recent jobs
    n = MAX_STEPS_PER_KIND
    return moves[:n] + asks[:n] + cuts[:n]


def _could_show_in(
    ask: AskClassification, status: MatchStatus, by_index: dict[int, CVLine]
) -> CVLine | None:
    """The one bullet the model thinks may hide this ask: only for gaps,
    only a real work bullet."""
    if status not in ("listed", "missing"):
        return None
    for i in ask.could_show_in:
        line = by_index.get(i)
        if line and line.kind == "work" and line.bullet:
            return line
    return None


def latest_title(
    parsed: ParseResponse, fixes: list[ApprovedFix] | None = None
) -> str | None:
    """The most recent job title, as the user last edited it."""
    job = next((j for j in parsed.work_experience if j.title), None)
    if job is None or job.title is None:
        return None
    where = role_label(job.employer, job.title)
    revised = revision_for(job.title, where, fix_map(fixes or []))
    return job.title if revised is None else (without_bold(revised).strip() or None)


def _resolve(
    result: MatchClassifications,
    lines: list[CVLine],
    jd_text: str = "",
) -> JDMatchResult:
    by_index = {line.index: line for line in lines}
    rows: list[MatchedAsk] = []
    seen: set[str] = set()

    for ask in result.asks[:MAX_ASKS]:
        text = ask.ask.strip()
        if not text or text.lower() in seen:
            continue
        seen.add(text.lower())
        cited = [by_index[i] for i in dict.fromkeys(ask.line_indices) if i in by_index]
        status = _status(ask, cited)
        # a row shows only the lines that prove its group
        shown = {
            "have": [line for line in cited if line.kind == "work"],
            "close": [line for line in cited if line.kind == "work"],
            "listed": [line for line in cited if line.kind != "work"],
            "missing": [],
        }[status]
        similar = _similar(ask, cited) if status == "close" else None
        note = (
            _plain(ask.note)[:MAX_NOTE_CHARS]
            if status == ask.status
            else _DOWNGRADE_NOTES.get(status, _plain(ask.note)[:MAX_NOTE_CHARS])
        )
        # The model can miss a tool a work line names outright ("CI/CD"
        # filed as skills-only next to a CI/CD pipeline bullet, 2026-12-27).
        # A name in a work line is proof code can check, so it lifts the row.
        names = [t.strip() for t in ask.terms if len(t.strip()) >= MIN_TERM_CHARS]
        found, proof = _named_in_work(names, lines)
        unshown = [t for t in names if t not in found]
        if found and status != "have":
            if not unshown or ask.either_is_enough:
                status, shown, similar = "have", proof[:2], None
                note = "Your work names it."
            elif status != "close":
                # "Python and PyTorch" with only Python shown is close, not
                # missing (seen live 2026-12-27)
                status, shown, similar = "close", proof[:2], ", ".join(found)
                note = f"Your work shows {', '.join(found)}, not {', '.join(unshown)}."
        rows.append(
            MatchedAsk(
                ask=text,
                required=ask.required,
                status=status,
                lines=shown,
                similar=similar,
                note=note,
                next_step=_next_step(ask, status),
                could_show_in=_could_show_in(ask, status, by_index),
                unshown=unshown,
            )
        )

    # required asks first, then the order the post gave them
    rows.sort(key=lambda r: not r.required)
    return JDMatchResult(
        asks=rows,
        have=sum(r.status == "have" for r in rows),
        listed=sum(r.status == "listed" for r in rows),
        close=sum(r.status == "close" for r in rows),
        missing=sum(r.status == "missing" for r in rows),
        readiness=readiness(rows),
        posted_pay=checked_pay(result.posted_pay, jd_text),
        tailoring=tailoring_steps(rows, lines),
        job=job_facts(result.place, result.contacts, jd_text),
    )


def _with_title_check(
    result: JDMatchResult, parsed: ParseResponse, fixes: list[ApprovedFix] | None
) -> JDMatchResult:
    """Worked out on every call, never cached: an edited title must count
    the moment the user checks again."""
    check = title_check(
        latest_title(parsed, fixes), result.job.title or "", result.job.level
    )
    return result.model_copy(update={"title_check": check})


async def match_jd(
    jd_text: str, parsed: ParseResponse, fixes: list[ApprovedFix] | None = None
) -> JDMatchResult:
    """Match a job post against a parsed CV. Raises JDMatchError on failure."""
    if not jd_match_enabled():
        logger.error("jd match unavailable: ANTHROPIC_API_KEY is not set")
        raise JDMatchError("Job matching isn't available right now.")
    lines = build_cv_lines(parsed, fixes)
    if not lines:
        raise JDMatchError(
            "We couldn't find any work lines or skills in your CV to compare."
        )

    timeline = cv_timeline(parsed)
    cache_path = _cache_path(jd_text, lines, timeline)
    try:
        if disk_cache_enabled() and cache_path.exists():
            return _with_title_check(
                JDMatchResult(**json.loads(cache_path.read_text())), parsed, fixes
            )
    except Exception:
        logger.exception("jd match cache read failed")

    try:
        result = await asyncio.wait_for(
            asyncio.to_thread(_classify, jd_text, lines, timeline),
            timeout=MATCH_TIMEOUT_SECONDS,
        )
    except Exception as exc:
        logger.exception("jd match failed")
        raise JDMatchError("The match didn't finish. Try again.") from exc

    resolved = _resolve(result, lines, jd_text)
    if disk_cache_enabled():
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(resolved.model_dump_json())
        except OSError:
            pass  # a read-only filesystem shouldn't break matching
    return _with_title_check(resolved, parsed, fixes)

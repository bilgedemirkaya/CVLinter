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
temperature 0, cached by content hash + prompt version. The output schema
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

from pydantic import BaseModel

from app.models import ParseResponse
from app.services.content_lint import skills_section_items
from app.services.disk_cache import disk_cache_enabled

logger = logging.getLogger("cvlinter.jd_match")

MODEL = "claude-haiku-4-5-20251001"
MATCH_TIMEOUT_SECONDS = 60.0
PROMPT_VERSION = "jd-match/v7"  # cache key: bump when prompt OR post-processing changes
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


class MatchClassifications(BaseModel):
    asks: list[AskClassification]


class MatchedAsk(BaseModel):
    """One row of the table, citations resolved for display."""

    ask: str
    required: bool
    status: MatchStatus
    lines: list[CVLine]
    similar: str | None
    note: str
    next_step: str | None  # None when they already have it


class JDMatchResult(BaseModel):
    asks: list[MatchedAsk]
    have: int
    listed: int
    close: int
    missing: int
    method_version: str = PROMPT_VERSION


# When the code moves an ask to a lower group than the model chose, the
# model's note describes the claim that failed, so it's replaced.
_DOWNGRADE_NOTES: dict[MatchStatus, str] = {
    "listed": "Named in your skills or summary, but no work line shows it.",
    "missing": "Nothing in your CV clearly shows it.",
}


# Used when the model gave no step, or wrote it for a group the code then
# moved the ask out of.
_DEFAULT_NEXT_STEPS: dict[MatchStatus, str] = {
    "listed": "Use it in a project or task you can point to, so your work shows it.",
    "close": "Build a small side project with it. Your similar experience gives you a head start.",
    "missing": "Get hands-on with it: a small side project or a short course is a good start.",
}


# A step that talks about writing is CV advice in disguise ("add your years
# to the CV summary", seen live 2026-12-26). Those get the plain default.
_WRITING_ADVICE = re.compile(
    r"\b(cv|resume|summary|bullet|work experience|describe|document|"
    r"write|mention|highlight|list)\b",
    re.IGNORECASE,
)


def _next_step(ask: AskClassification, status: MatchStatus) -> str | None:
    """Career advice for asks they don't fully have: actions to take, never
    words to put in the CV."""
    if status == "have":
        return None
    step = ask.next_step.strip().replace("\u2014", ",")[:MAX_STEP_CHARS]
    if not step or status != ask.status or _WRITING_ADVICE.search(step):
        return _DEFAULT_NEXT_STEPS[status]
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
   Merge duplicates. At most 15, fewer is better than padded. Write each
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

Only use line numbers that exist. Be strict: calling something a match when
it isn't hurts the candidate more than an honest gap.

"note" says what you found in at most 15 words. Plain everyday English, no
jargon, plain punctuation, never an em dash.

3. "next_step": for listed, close and missing, one practical thing they
   could do to become a stronger candidate for this ask, in at most 20
   words. Things a person does: use it at work, build a small side project
   with it, contribute to an open source project that uses it, or take a
   course on it. Be specific to the ask ("Build a small API on AWS Lambda"
   beats "learn AWS"). Never name a course, school, website or company. For
   have, leave it "". Same style rules as "note". Never mention the CV,
   writing, describing or documenting anything.

Never suggest wording, keywords, or things to add to the CV. The next step
is something to do, not something to write."""


def jd_match_enabled() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def build_cv_lines(parsed: ParseResponse) -> list[CVLine]:
    lines: list[CVLine] = []

    def add(kind: LineKind, where: str, text: str) -> None:
        text = text.strip()
        if text:
            lines.append(
                CVLine(
                    index=len(lines), kind=kind, where=where, text=text[:MAX_LINE_CHARS]
                )
            )

    if parsed.summary:
        add("summary", "summary", parsed.summary)
    for job in parsed.work_experience:
        where = job.employer or job.title or "work experience"
        for bullet in job.bullets:
            add("work", where, bullet)
    for project in parsed.projects:
        where = f"Project: {project.name}" if project.name else "Projects"
        if project.description:
            add("work", where, project.description)
        for bullet in project.bullets:
            add("work", where, bullet)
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
        max_tokens=4000,
        temperature=0,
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


def _similar(ask: AskClassification, cited: list[CVLine]) -> str | None:
    """The similar thing the candidate used, only if a cited work line
    actually says it. A name the CV doesn't contain is never shown."""
    similar = ask.similar.strip()
    if similar and any(
        similar.lower() in line.text.lower() for line in cited if line.kind == "work"
    ):
        return similar
    return None


def _resolve(result: MatchClassifications, lines: list[CVLine]) -> JDMatchResult:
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
        rows.append(
            MatchedAsk(
                ask=text,
                required=ask.required,
                status=status,
                lines=shown,
                similar=_similar(ask, cited) if status == "close" else None,
                note=(
                    ask.note.strip()[:MAX_NOTE_CHARS]
                    if status == ask.status
                    else _DOWNGRADE_NOTES.get(status, ask.note.strip()[:MAX_NOTE_CHARS])
                ),
                next_step=_next_step(ask, status),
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
    )


async def match_jd(jd_text: str, parsed: ParseResponse) -> JDMatchResult:
    """Match a job post against a parsed CV. Raises JDMatchError on failure."""
    if not jd_match_enabled():
        logger.error("jd match unavailable: ANTHROPIC_API_KEY is not set")
        raise JDMatchError("Job matching isn't available right now.")
    lines = build_cv_lines(parsed)
    if not lines:
        raise JDMatchError(
            "We couldn't find any work lines or skills in your CV to compare."
        )

    timeline = cv_timeline(parsed)
    cache_path = _cache_path(jd_text, lines, timeline)
    try:
        if disk_cache_enabled() and cache_path.exists():
            return JDMatchResult(**json.loads(cache_path.read_text()))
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

    resolved = _resolve(result, lines)
    if disk_cache_enabled():
        try:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(resolved.model_dump_json())
        except OSError:
            pass  # a read-only filesystem shouldn't break matching
    return resolved

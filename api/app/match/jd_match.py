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

Design, as in checks/llm.py: one structured Haiku call per (job post, CV) pair,
medium effort, cached by content hash + prompt version. The output schema
classifies and cites. It has no field for suggested wording or keywords, so
the match can show a gap but can't paper over it.

Unlike the lint lane this IS the feature, so failures surface as errors
instead of degrading silently. Rebuilt 2026-12-24 from the version removed
on 2026-08-02 (see ROADMAP Phase 3). Explained on /guide.
"""

import asyncio
import json
import logging
import os
import re

from app.cache import cache_key, cached, store
from app.match.cv_lines import build_cv_lines, cv_timeline, latest_title
from app.match.facts import checked_pay, job_facts, title_check
from app.match.models import (
    AskClassification,
    CVLine,
    JDMatchResult,
    MatchClassifications,
    MatchedAsk,
    MatchStatus,
)
from app.match.prompt import (
    MAX_ASKS,
    MAX_NOTE_CHARS,
    MAX_STEP_CHARS,
    MODEL,
    PROMPT_VERSION,
    SYSTEM_PROMPT,
)
from app.match.readiness import readiness
from app.match.tailoring import tailoring_steps
from app.models import ApprovedFix, ParseResponse
from app.spend import ai_budget_left, record_spend

logger = logging.getLogger("cvlinter.jd_match")


MATCH_TIMEOUT_SECONDS = 90.0


# When the code moves an ask to a lower group than the model chose, the
# model's note describes the claim that failed, so it's replaced.
_DOWNGRADE_NOTES: dict[MatchStatus, str] = {
    "listed": "Named in your skills or summary, but no work line shows it.",
    "missing": "Nothing in your CV clearly shows it.",
}


# A step that talks about writing is CV advice in disguise ("add your years
# to the CV summary", seen live 2026-12-26). Those are dropped.
WRITING_ADVICE = re.compile(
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
    if not step or WRITING_ADVICE.search(step) or _PROVIDER.search(step):
        return None
    return step


class JDMatchError(Exception):
    """The match couldn't run; the endpoint turns this into an HTTP error."""


class MatchPausedError(JDMatchError):
    """Today's AI spending limit is reached; matches start again tomorrow."""


MATCH_PAUSED = "Job match is paused for today. It's back tomorrow."


def jd_match_enabled() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def classify(jd_text: str, lines: list[CVLine], timeline: dict) -> MatchClassifications:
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
    record_spend(response.usage)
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


def resolve(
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
        job=job_facts(result.place, jd_text),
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
    key = cache_key(
        [
            PROMPT_VERSION,
            MODEL,
            jd_text,
            [line.model_dump() for line in lines],
            timeline,
        ]
    )
    if (hit := cached("jd", key)) is not None:
        return _with_title_check(JDMatchResult(**hit), parsed, fixes)
    if not ai_budget_left():
        raise MatchPausedError(MATCH_PAUSED)

    try:
        result = await asyncio.wait_for(
            asyncio.to_thread(classify, jd_text, lines, timeline),
            timeout=MATCH_TIMEOUT_SECONDS,
        )
    except Exception as exc:
        logger.exception("jd match failed")
        raise JDMatchError("The match didn't finish. Try again.") from exc

    resolved = resolve(result, lines, jd_text)
    store("jd", key, resolved.model_dump(mode="json"))
    return _with_title_check(resolved, parsed, fixes)

"""Likely interview questions for a job, built from a finished match.

Two kinds, each tied to something real:
- dig-in: for an ask the CV shows (have or close), a question about one of
  the cited lines that checks the experience is real or gets the detail
  behind it. Code keeps it only if it points at a line that ask cites.
- scenario: for a gap (listed or missing), a situation from this job's own
  work, to see how they'd think about it.

Each question says what the interviewer is checking. There are no model
answers: the point is to prepare a true story in their own words, the
same reason we never write CV lines. One Haiku call, on request, cached.
"""

import json
import logging
from typing import Literal

from pydantic import BaseModel

from app.cache import cache_key, cached, store
from app.claude import MODEL, ClaudeError, ask_claude
from app.match.cv_lines import build_cv_lines
from app.match.jd_match import MATCH_PAUSED, JDMatchError, plain
from app.match.models import CVLine, MatchedAsk
from app.models import ApprovedFix, ParseResponse, Profile
from app.spend import ai_budget_left

logger = logging.getLogger("cvlinter.questions")

PROMPT_VERSION = "questions/v1"  # cache key: bump when the prompt changes
TIMEOUT_SECONDS = 60.0
MAX_DIG_IN = 4
MAX_SCENARIOS = 3
MAX_QUESTION_CHARS = 240
MAX_CHECKING_CHARS = 120

QuestionKind = Literal["dig-in", "scenario"]

SYSTEM_PROMPT = """You are an experienced interviewer for the job in the
post. You have the candidate's CV lines and a table of what the job asks
for: each ask, whether the CV shows it ("have", "close") or not ("listed",
"missing"), and the CV lines behind it. "candidate" gives their level, ""
if unknown.

Write the questions you would really ask this person. Never generic ones
("tell me about yourself", "what are your strengths", "why this company").

1. "dig-in", at most 4: for asks they have or are close on. Pick one cited
   line ("line_index") and ask what would show the experience is real or
   get the detail behind it: their own part versus the team's, how they
   measured a number in the line, a trade-off they made, what went wrong.
   Name the specific thing from the line.
2. "scenario", at most 3: for asks that are listed or missing, a short,
   concrete situation from this job's work, asking what they would do or
   check first. Pitch it at their level. "line_index" is null.

"ask" is the ask the question is about, exactly as given. "checking" says
what you want to find out, in at most 15 words. Plain everyday English, no
jargon, no em dashes. Never write or suggest an answer."""


class QuestionDraft(BaseModel):
    """The model's output: a question, never an answer."""

    kind: QuestionKind
    ask: str
    line_index: int | None
    question: str
    checking: str


class QuestionDrafts(BaseModel):
    questions: list[QuestionDraft]


class InterviewQuestion(BaseModel):
    kind: QuestionKind
    ask: str
    question: str
    checking: str
    line: CVLine | None  # the CV line a dig-in question is about


class QuestionsRequest(BaseModel):
    """A finished match, sent back for its questions: the browser holds the
    CV and the match, since nothing is stored on the server."""

    jd_text: str
    result: ParseResponse
    asks: list[MatchedAsk]
    fixes: list[ApprovedFix] = []
    profile: Profile = Profile()


class InterviewQuestions(BaseModel):
    questions: list[InterviewQuestion]
    method_version: str = PROMPT_VERSION


def _table(asks: list[MatchedAsk], lines: list[CVLine]) -> list[dict]:
    """The match table, with each cited line looked up in the CV as it is
    now. A line the client sent that isn't in the CV is dropped."""
    by_text = {line.text: line for line in lines}
    return [
        {
            "ask": a.ask,
            "status": a.status,
            "line_indices": [
                by_text[c.text].index for c in a.lines if c.text in by_text
            ],
        }
        for a in asks
    ]


def checked_questions(
    drafts: QuestionDrafts, table: list[dict], lines: list[CVLine]
) -> list[InterviewQuestion]:
    """Keep a dig-in only on a line its ask really cites, and a scenario only
    on a gap. Caps each kind."""
    by_ask = {row["ask"]: row for row in table}
    by_index = {line.index: line for line in lines}
    kept: list[InterviewQuestion] = []
    counts = {"dig-in": 0, "scenario": 0}
    caps = {"dig-in": MAX_DIG_IN, "scenario": MAX_SCENARIOS}
    for d in drafts.questions:
        row = by_ask.get(d.ask)
        question, checking = plain(d.question), plain(d.checking)
        if not row or not question or counts[d.kind] >= caps[d.kind]:
            continue
        line = None
        if d.kind == "dig-in":
            index = d.line_index
            if index is None or index not in row["line_indices"]:
                continue
            if row["status"] not in ("have", "close"):
                continue
            line = by_index[index]
        elif row["status"] not in ("listed", "missing"):
            continue
        counts[d.kind] += 1
        kept.append(
            InterviewQuestion(
                kind=d.kind,
                ask=d.ask,
                question=question[:MAX_QUESTION_CHARS],
                checking=checking[:MAX_CHECKING_CHARS],
                line=line,
            )
        )
    return kept


async def interview_questions(
    jd_text: str,
    parsed: ParseResponse,
    asks: list[MatchedAsk],
    fixes: list[ApprovedFix] | None = None,
    profile: Profile | None = None,
) -> InterviewQuestions:
    """Raises JDMatchError on failure, like the match itself."""
    lines = build_cv_lines(parsed, fixes)
    table = _table(asks, lines)
    candidate = {"level": (profile.level if profile else None) or ""}
    payload = {
        "job_post": jd_text,
        "cv_lines": [line.model_dump() for line in lines],
        "asks": table,
        "candidate": candidate,
    }
    key = cache_key([PROMPT_VERSION, MODEL, payload])
    if (hit := cached("questions", key)) is not None:
        return InterviewQuestions(**hit)
    if not ai_budget_left():
        raise JDMatchError(MATCH_PAUSED, status=503)
    try:
        drafts = await ask_claude(
            system=SYSTEM_PROMPT,
            content=json.dumps(payload),
            answer=QuestionDrafts,
            effort="medium",
            timeout=TIMEOUT_SECONDS,
        )
    except ClaudeError as exc:
        logger.error("interview questions failed: %s", exc)
        raise JDMatchError("The questions didn't finish. Try again.") from exc
    result = InterviewQuestions(questions=checked_questions(drafts, table, lines))
    store("questions", key, result.model_dump(mode="json"))
    return result

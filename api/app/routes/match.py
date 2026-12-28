"""Job match: a pasted job post against the CV the browser holds."""

import logging
import time

from fastapi import APIRouter, Depends, HTTPException

from app.match.jd_match import JDMatchError, match_jd
from app.match.models import JDMatchResult
from app.match.questions import (
    InterviewQuestions,
    QuestionsRequest,
    interview_questions,
)
from app.models import MatchRequest
from app.routes.limits import rate_limit
from app.telemetry import log_match_metrics

logger = logging.getLogger("cvlinter.api")
router = APIRouter()

MIN_JD_CHARS = 100
MAX_JD_CHARS = 20_000


@router.post("/match", dependencies=[Depends(rate_limit("match"))])
async def match_cv_to_job(body: MatchRequest) -> JDMatchResult:
    jd_text = body.jd_text.strip()
    if len(jd_text) < MIN_JD_CHARS:
        raise HTTPException(
            status_code=400,
            detail="That's too short to be a job post. Paste the whole post.",
        )
    if len(jd_text) > MAX_JD_CHARS:
        raise HTTPException(
            status_code=413,
            detail="That job post is very long. Paste just the role and what "
            "they ask for.",
        )

    started = time.perf_counter()
    try:
        result = await match_jd(jd_text, body.result, body.fixes, body.profile)
    except JDMatchError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc
    log_match_metrics(result, time.perf_counter() - started)
    return result


@router.post("/match/questions", dependencies=[Depends(rate_limit("match"))])
async def questions_for_job(body: QuestionsRequest) -> InterviewQuestions:
    jd_text = body.jd_text.strip()
    if not MIN_JD_CHARS <= len(jd_text) <= MAX_JD_CHARS or not body.asks:
        raise HTTPException(status_code=400, detail="Run the match first.")
    try:
        return await interview_questions(
            jd_text, body.result, body.asks, body.fixes, body.profile
        )
    except JDMatchError as exc:
        raise HTTPException(status_code=exc.status, detail=str(exc)) from exc

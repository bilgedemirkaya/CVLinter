"""Job match: a pasted job post against the CV the browser holds."""

import logging
import time

from fastapi import APIRouter, Depends, HTTPException

from app.match.cv_lines import build_cv_lines
from app.match.jd_match import (
    JDMatchError,
    MatchPausedError,
    jd_match_enabled,
    match_jd,
)
from app.match.models import JDMatchResult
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
    if not jd_match_enabled():
        logger.error("match unavailable: ANTHROPIC_API_KEY is not set")
        raise HTTPException(
            status_code=503, detail="Job matching isn't available right now."
        )
    if not build_cv_lines(body.result, body.fixes):
        raise HTTPException(
            status_code=422,
            detail="We couldn't find any work lines or skills in your CV to compare.",
        )

    started = time.perf_counter()
    try:
        result = await match_jd(jd_text, body.result, body.fixes)
    except MatchPausedError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except JDMatchError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    log_match_metrics(result, time.perf_counter() - started)
    return result

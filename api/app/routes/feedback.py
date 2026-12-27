"""The contact form: one message relayed by mail, never stored or logged."""

import logging
import time

from fastapi import APIRouter, Depends, HTTPException

from app.feedback import FeedbackError, FeedbackSent, feedback_enabled, send_feedback
from app.models import FeedbackRequest
from app.routes.limits import rate_limit

logger = logging.getLogger("cvlinter.api")
router = APIRouter()

MAX_FEEDBACK_CHARS = 4000
MAX_FIELD_CHARS = 200


@router.post("/feedback", dependencies=[Depends(rate_limit("feedback"))])
async def submit_feedback(body: FeedbackRequest) -> FeedbackSent:
    name = body.name.strip()
    email = body.email.strip()
    message = body.message.strip()
    if not name or not email or len(message) < 10:
        raise HTTPException(
            status_code=400,
            detail="Add your name, your email, and a message of at least "
            "10 characters.",
        )
    if "@" not in email or " " in email or len(email) > MAX_FIELD_CHARS:
        raise HTTPException(status_code=400, detail="That email doesn't look right.")
    if len(message) > MAX_FEEDBACK_CHARS or len(name) > MAX_FIELD_CHARS:
        raise HTTPException(
            status_code=413,
            detail=f"Keep the message under {MAX_FEEDBACK_CHARS} characters.",
        )
    if body.trap:
        # a bot filled the hidden field; accept and drop
        return FeedbackSent(sent=True)
    if not feedback_enabled():
        raise HTTPException(
            status_code=503,
            detail="The contact form isn't configured on this server. "
            "Mail us directly instead.",
        )

    started = time.perf_counter()
    try:
        await send_feedback(name, email, message)
    except FeedbackError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    # counts and timing only, never the message
    logger.info(
        "feedback_sent chars=%d duration=%.1fs",
        len(message),
        time.perf_counter() - started,
    )
    return FeedbackSent(sent=True)

"""The "this is wrong" button on a problem: one anonymous log line per click.

It says which check misfired and which reader read the CV, so we can see
which checks are noisy, on which reader. Never the line, never the CV.
Disclosed on /privacy.
"""

from fastapi import APIRouter, Depends, HTTPException

from app.models import FlagRequest
from app.routes.limits import rate_limit
from app.rules import rule_for
from app.telemetry import log_flag

router = APIRouter()


@router.post("/flag", status_code=204, dependencies=[Depends(rate_limit("flag"))])
async def flag_finding(body: FlagRequest) -> None:
    if rule_for(body.rule) is None:
        raise HTTPException(status_code=400, detail="Unknown check.")
    log_flag(body.rule, body.reader)

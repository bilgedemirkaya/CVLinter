"""Reading a CV and re-judging it: /parse, /recheck and /lint/line."""

import time
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile

from app.checks.content import LineLint, known_words, lint_line
from app.checks.field import looks_like_software_cv
from app.checks.llm import detect_llm_content
from app.checks.profile import PROFILE_RULES, detect_profile
from app.checks.report import deterministic_findings
from app.checks.score import compute_score
from app.models import Finding, LintLineRequest, ParseResponse, RecheckRequest
from app.parsing.mapper import map_resume
from app.parsing.read import read_cv
from app.routes.limits import rate_limit
from app.telemetry import log_parse_metrics

router = APIRouter()

ALLOWED_EXTENSIONS = {".pdf", ".docx"}
MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_LINE_CHARS = 2000


# the file plus the multipart wrapping around it; refused before it's read,
# and before the rate limit runs (the form is parsed first)
@router.post(
    "/parse",
    dependencies=[Depends(rate_limit("parse"))],
    max_body_size=MAX_FILE_SIZE + 64 * 1024,
)
async def parse_upload(file: UploadFile) -> ParseResponse:
    extension = Path(file.filename or "").suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type '{extension or 'unknown'}'. "
            "Upload a PDF or DOCX.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")

    started = time.perf_counter()
    raw, parser = await read_cv(content, file.filename or f"cv{extension}")
    response = map_resume(raw)
    response.reader = parser
    response.software_cv = looks_like_software_cv(response)
    response.findings = deterministic_findings(raw, response)
    response.findings += await detect_llm_content(response)  # no-op unless CONTENT_LLM
    response.score = compute_score(response)  # parse lane only, by construction
    log_parse_metrics(response, extension, parser, time.perf_counter() - started)
    return response


@router.post("/recheck", dependencies=[Depends(rate_limit("check"))])
async def recheck_for_profile(body: RecheckRequest) -> list[Finding]:
    """The report's findings, re-judged for the level and role the candidate
    gave. Only the profile rules are recomputed, from the parse the browser
    already holds: no new parse, no LLM call, nothing stored."""
    result = body.result
    kept = [f for f in result.findings if f.rule not in PROFILE_RULES]
    return kept + detect_profile(result.raw, result, body.profile)


@router.post("/lint/line", dependencies=[Depends(rate_limit("check"))])
async def lint_single_line(body: LintLineRequest) -> LineLint:
    """Re-evaluate one rewritten bullet or summary with the report's own
    rules, so the preview can answer "is it better now?" the moment an
    inline edit is saved. No LLM, no storage."""
    text = body.text.strip()
    if not text or len(text) > MAX_LINE_CHARS:
        raise HTTPException(status_code=400, detail="Send one line of text.")
    return lint_line(text, body.kind, known_words(body.skills))

import logging
import os
import time
from collections import defaultdict, deque
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Secrets live in the repo-root .env; load it so `uvicorn main:app` just works.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from app.models import (  # noqa: E402
    ExportRequest,
    Finding,
    ParseResponse,
    Profile,
    RevisionRequest,
)
from app.services.affinda_parser import get_parser  # noqa: E402
from app.services.content_lint import (  # noqa: E402
    LineLint,
    lint_line,
)
from app.services.export_pdf import (  # noqa: E402
    PreviewRender,
    render_pdf,
    render_preview,
)
from app.services.feedback import (  # noqa: E402
    FeedbackError,
    FeedbackSent,
    feedback_enabled,
    send_feedback,
)
from app.services.jd_match import (  # noqa: E402
    JDMatchError,
    JDMatchResult,
    build_cv_lines,
    jd_match_enabled,
    match_jd,
)
from app.services.llm_lint import detect_llm_content  # noqa: E402
from app.services.mapper import map_resume  # noqa: E402
from app.services.profile_lint import PROFILE_RULES, detect_profile  # noqa: E402
from app.services.report import deterministic_findings  # noqa: E402
from app.services.revision import (  # noqa: E402
    METHOD_VERSION as REVISION_VERSION,
)
from app.services.revision import (  # noqa: E402
    RevisionError,
    revise_bullet,
    revision_enabled,
)
from app.services.score import compute_score  # noqa: E402
from app.services.telemetry import (  # noqa: E402
    log_export_metrics,
    log_match_metrics,
    log_parse_metrics,
    log_revision_metrics,
)

# Telemetry logs to stdout (Fly captures it); uvicorn doesn't configure
# app loggers, so give the root logger a handler.
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
logger = logging.getLogger("cvlinter.api")

app = FastAPI(title="Cvlinter API")

# Comma-separated. Origins must match the browser's Origin header exactly,
# so strip whitespace and trailing slashes that would silently break CORS.
_default_origins = (
    "http://localhost:3000,https://cvlinter.com,https://cv-linter.vercel.app"
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip().rstrip("/")
        for origin in os.environ.get("ALLOWED_ORIGINS", _default_origins).split(",")
        if origin.strip()
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


ALLOWED_EXTENSIONS = {".pdf", ".docx"}
MAX_FILE_SIZE = 10 * 1024 * 1024

# Per-IP ceilings, one bucket per cost center: parses spend Affinda credits,
# matches spend (much cheaper) LLM tokens. In-memory: resets on restart,
# which is acceptable for a courtesy limit.
RATE_LIMIT_PER_HOUR = int(os.environ.get("PARSE_RATE_LIMIT_PER_HOUR", "20"))
REVISION_RATE_LIMIT_PER_HOUR = int(os.environ.get("REVISION_RATE_LIMIT_PER_HOUR", "60"))
EXPORT_RATE_LIMIT_PER_HOUR = int(os.environ.get("EXPORT_RATE_LIMIT_PER_HOUR", "30"))
# Refetched on every approved fix; renders layout (no PDF write), so it
# stays cheaper than /export but is no longer free.
PREVIEW_RATE_LIMIT_PER_HOUR = int(os.environ.get("PREVIEW_RATE_LIMIT_PER_HOUR", "240"))
# String checks on one line; fired per inline rewrite.
LINE_LINT_RATE_LIMIT_PER_HOUR = int(
    os.environ.get("LINE_LINT_RATE_LIMIT_PER_HOUR", "600")
)
# Deliberately tight: this one relays a message outward, so it's the spam
# surface.
FEEDBACK_RATE_LIMIT_PER_HOUR = int(os.environ.get("FEEDBACK_RATE_LIMIT_PER_HOUR", "5"))
RATE_WINDOW_SECONDS = 3600
_parse_times: dict[str, deque[float]] = defaultdict(deque)
_revision_times: dict[str, deque[float]] = defaultdict(deque)
_export_times: dict[str, deque[float]] = defaultdict(deque)
_preview_times: dict[str, deque[float]] = defaultdict(deque)
_line_lint_times: dict[str, deque[float]] = defaultdict(deque)
# Each match is a paid model call, so it gets its own, tighter bucket.
MATCH_RATE_LIMIT_PER_HOUR = int(os.environ.get("MATCH_RATE_LIMIT_PER_HOUR", "30"))
_match_times: dict[str, deque[float]] = defaultdict(deque)
MIN_JD_CHARS = 100
MAX_JD_CHARS = 20_000
_feedback_times: dict[str, deque[float]] = defaultdict(deque)


def _client_ip(request: Request) -> str:
    # Behind Fly's proxy request.client.host is the proxy, not the user —
    # every user would share one rate-limit bucket. Fly-Client-IP is set by
    # the edge; X-Forwarded-For's first hop covers other proxies.
    fly_ip = request.headers.get("fly-client-ip")
    if fly_ip:
        return fly_ip
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _check_rate_limit(
    client_ip: str, times: dict[str, deque[float]], limit: int, what: str
) -> None:
    now = time.monotonic()
    # Evict idle clients so the map can't grow without bound.
    stale = [
        ip
        for ip, window in times.items()
        if not window or now - window[-1] > RATE_WINDOW_SECONDS
    ]
    for ip in stale:
        del times[ip]

    window = times[client_ip]
    while window and now - window[0] > RATE_WINDOW_SECONDS:
        window.popleft()
    if len(window) >= limit:
        raise HTTPException(
            status_code=429,
            detail=f"That's {limit} {what} in an hour, the ceiling. "
            "It resets on its own; try again in a while.",
        )
    window.append(now)


@app.post("/parse")
async def parse_cv(request: Request, file: UploadFile) -> ParseResponse:
    _check_rate_limit(_client_ip(request), _parse_times, RATE_LIMIT_PER_HOUR, "parses")
    extension = Path(file.filename or "").suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail=f"Unsupported file type '{extension or 'unknown'}'. "
            "Upload a PDF or DOCX.",
        )

    # Read at most one byte past the limit — an oversized body must not be
    # buffered whole just to be rejected.
    content = await file.read(MAX_FILE_SIZE + 1)
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413, detail="File is larger than 10MB. Upload a smaller CV."
        )

    started = time.perf_counter()
    raw = await get_parser().parse_cv(content, file.filename or f"cv{extension}")
    response = map_resume(raw)
    response.findings = deterministic_findings(raw, response)
    response.findings += await detect_llm_content(response)  # no-op unless CONTENT_LLM
    response.score = compute_score(response)  # parse lane only, by construction
    log_parse_metrics(response, extension, time.perf_counter() - started)
    return response


MAX_ANSWERS = 3
MAX_ANSWER_CHARS = 500


@app.post("/revise")
async def revise_flagged_bullet(
    request: Request, body: RevisionRequest
) -> dict[str, str]:
    _check_rate_limit(
        _client_ip(request),
        _revision_times,
        REVISION_RATE_LIMIT_PER_HOUR,
        "suggestions",
    )
    bullet = body.bullet.strip()
    if not (10 <= len(bullet) <= 600):
        raise HTTPException(
            status_code=400,
            detail="That doesn't look like a CV bullet (10-600 characters).",
        )
    answers = [a.strip() for a in body.answers if a.strip()]
    if len(answers) > MAX_ANSWERS or any(len(a) > MAX_ANSWER_CHARS for a in answers):
        raise HTTPException(
            status_code=400,
            detail="Answers are limited to 3, up to 500 characters each.",
        )
    if not revision_enabled():
        logger.error("revision requested but ANTHROPIC_API_KEY is not set")
        raise HTTPException(
            status_code=503, detail="Suggestions aren't available right now."
        )

    started = time.perf_counter()
    try:
        revised = await revise_bullet(body.rule, bullet, answers, body.role_label)
    except RevisionError as exc:
        log_revision_metrics(body.rule, False, time.perf_counter() - started)
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    log_revision_metrics(body.rule, True, time.perf_counter() - started)
    return {"revised": revised, "method_version": REVISION_VERSION}


def _require_exportable(cv: ParseResponse) -> None:
    has_content = bool(
        cv.contact.name or cv.work_experience or cv.education or cv.skills_flat
    )
    if not has_content:
        raise HTTPException(
            status_code=422,
            detail="The parsed CV is too empty to export. Fix the parse first.",
        )


MAX_FEEDBACK_CHARS = 4000


class FeedbackRequest(BaseModel):
    name: str
    email: str
    message: str
    # Bots fill hidden fields; humans don't. Cheaper and kinder than a
    # captcha, and it never blocks a real person.
    trap: str = ""


@app.post("/feedback")
async def submit_feedback(request: Request, body: FeedbackRequest) -> FeedbackSent:
    """Relay one contact-form message. Nothing is stored, and the message
    body never reaches a log line."""
    _check_rate_limit(
        _client_ip(request), _feedback_times, FEEDBACK_RATE_LIMIT_PER_HOUR, "messages"
    )
    name = body.name.strip()
    email = body.email.strip()
    message = body.message.strip()
    if not name or not email or len(message) < 10:
        raise HTTPException(
            status_code=400,
            detail="Add your name, your email, and a message of at least "
            "10 characters.",
        )
    if "@" not in email or " " in email or len(email) > 200:
        raise HTTPException(status_code=400, detail="That email doesn't look right.")
    if len(message) > MAX_FEEDBACK_CHARS or len(name) > 200:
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


class LintLineRequest(BaseModel):
    text: str


@app.post("/lint/line")
async def lint_single_line(request: Request, body: LintLineRequest) -> LineLint:
    """Re-evaluate one rewritten line with the deterministic bullet rules,
    so the preview can answer "is it better now?" the moment an inline
    edit is saved. No LLM, no storage."""
    _check_rate_limit(
        _client_ip(request), _line_lint_times, LINE_LINT_RATE_LIMIT_PER_HOUR, "checks"
    )
    text = body.text.strip()
    if not text or len(text) > 2000:
        raise HTTPException(status_code=400, detail="Send one line of text.")
    return lint_line(text)


class MatchRequest(BaseModel):
    """A job post plus the parse the browser already holds. The CV comes
    back from the client because nothing is stored server side."""

    jd_text: str
    result: ParseResponse


@app.post("/match")
async def match_cv_to_job(request: Request, body: MatchRequest) -> JDMatchResult:
    _check_rate_limit(
        _client_ip(request), _match_times, MATCH_RATE_LIMIT_PER_HOUR, "matches"
    )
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
    if not build_cv_lines(body.result):
        raise HTTPException(
            status_code=422,
            detail="We couldn't find any work lines or skills in your CV to compare.",
        )

    started = time.perf_counter()
    try:
        result = await match_jd(jd_text, body.result)
    except JDMatchError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    log_match_metrics(result, time.perf_counter() - started)
    return result


class RecheckRequest(BaseModel):
    result: ParseResponse
    profile: Profile


@app.post("/recheck")
async def recheck_for_profile(request: Request, body: RecheckRequest) -> list[Finding]:
    """The report's findings, re-judged for the level and role the candidate
    gave. Only the profile rules are recomputed, from the parse the browser
    already holds: no new parse, no LLM call, nothing stored."""
    _check_rate_limit(
        _client_ip(request), _line_lint_times, LINE_LINT_RATE_LIMIT_PER_HOUR, "checks"
    )
    result = body.result
    kept = [f for f in result.findings if f.rule not in PROFILE_RULES]
    return kept + detect_profile(result.raw, result, body.profile)


@app.post("/export/preview")
async def export_preview(request: Request, body: ExportRequest) -> PreviewRender:
    """The export document for the report's preview pane: same builder AND
    same fit step as the PDF, plus page geometry for honest page edges."""
    _check_rate_limit(
        _client_ip(request), _preview_times, PREVIEW_RATE_LIMIT_PER_HOUR, "previews"
    )
    _require_exportable(body.cv)
    return render_preview(body.cv, body.fixes, body.section_order)


@app.post("/export")
async def export_ats_safe_pdf(request: Request, body: ExportRequest) -> Response:
    _check_rate_limit(
        _client_ip(request), _export_times, EXPORT_RATE_LIMIT_PER_HOUR, "exports"
    )
    cv = body.cv
    _require_exportable(cv)

    started = time.perf_counter()
    pdf = render_pdf(cv, body.fixes, body.section_order)
    log_export_metrics(len(body.fixes), len(pdf), time.perf_counter() - started)
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="cvlinter-ats-safe.pdf"'},
    )

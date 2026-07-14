import logging
import os
import time
from collections import defaultdict, deque
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware

# Secrets live in the repo-root .env; load it so `uvicorn main:app` just works.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from app.models import ParseResponse  # noqa: E402
from app.services.affinda_parser import get_parser  # noqa: E402
from app.services.content_lint import detect_content  # noqa: E402
from app.services.findings import detect_signals  # noqa: E402
from app.services.llm_lint import detect_llm_content  # noqa: E402
from app.services.mapper import map_resume  # noqa: E402
from app.services.score import compute_score  # noqa: E402
from app.services.telemetry import log_parse_metrics  # noqa: E402

# Telemetry logs to stdout (Fly captures it); uvicorn doesn't configure
# app loggers, so give the root logger a handler.
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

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

# Each parse costs an Affinda credit; a per-IP ceiling protects the credits
# from accidental (or deliberate) drains. In-memory: resets on restart, which
# is acceptable for a courtesy limit.
RATE_LIMIT_PER_HOUR = int(os.environ.get("PARSE_RATE_LIMIT_PER_HOUR", "20"))
RATE_WINDOW_SECONDS = 3600
_parse_times: dict[str, deque[float]] = defaultdict(deque)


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


def _check_rate_limit(client_ip: str) -> None:
    now = time.monotonic()
    # Evict idle clients so the map can't grow without bound.
    stale = [
        ip
        for ip, window in _parse_times.items()
        if not window or now - window[-1] > RATE_WINDOW_SECONDS
    ]
    for ip in stale:
        del _parse_times[ip]

    window = _parse_times[client_ip]
    while window and now - window[0] > RATE_WINDOW_SECONDS:
        window.popleft()
    if len(window) >= RATE_LIMIT_PER_HOUR:
        raise HTTPException(
            status_code=429,
            detail=f"That's {RATE_LIMIT_PER_HOUR} parses in an hour — the "
            "ceiling. It resets on its own; try again in a while.",
        )
    window.append(now)


@app.post("/parse")
async def parse_cv(request: Request, file: UploadFile) -> ParseResponse:
    _check_rate_limit(_client_ip(request))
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
    response.findings = detect_signals(raw, response) + detect_content(raw, response)
    response.findings += await detect_llm_content(response)  # no-op unless CONTENT_LLM
    response.score = compute_score(response)  # parse lane only, by construction
    log_parse_metrics(response, extension, time.perf_counter() - started)
    return response

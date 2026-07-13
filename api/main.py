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
from app.services.mapper import map_resume  # noqa: E402
from app.services.parse_signals import detect_signals  # noqa: E402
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

# Each parse costs an Affinda credit; a per-IP ceiling protects the demo from
# accidental (or deliberate) credit drains. In-memory, like everything today.
RATE_LIMIT_PER_HOUR = int(os.environ.get("PARSE_RATE_LIMIT_PER_HOUR", "20"))
_parse_times: dict[str, deque[float]] = defaultdict(deque)


def _check_rate_limit(client_ip: str) -> None:
    window = _parse_times[client_ip]
    now = time.monotonic()
    while window and now - window[0] > 3600:
        window.popleft()
    if len(window) >= RATE_LIMIT_PER_HOUR:
        raise HTTPException(
            status_code=429,
            detail=f"That's {RATE_LIMIT_PER_HOUR} parses in an hour — the "
            "demo's ceiling. It resets on its own; try again in a while.",
        )
    window.append(now)


@app.post("/parse")
async def parse_cv(request: Request, file: UploadFile) -> ParseResponse:
    _check_rate_limit(request.client.host if request.client else "unknown")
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
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413, detail="File is larger than 10MB. Upload a smaller CV."
        )

    started = time.perf_counter()
    raw = await get_parser().parse_cv(content, file.filename or f"cv{extension}")
    response = map_resume(raw)
    response.parse_signals = detect_signals(raw, response)
    response.score = compute_score(response)
    log_parse_metrics(response, extension, time.perf_counter() - started)
    return response

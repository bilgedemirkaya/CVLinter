"""The Cvlinter API: app setup only. Endpoints live in app/routes."""

import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# Secrets live in the repo-root .env; load it so `uvicorn main:app` just works.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from app.parsing.errors import ReadError  # noqa: E402
from app.routes import export, feedback, flag, match, parse  # noqa: E402
from app.routes.body_limit import BodyLimit  # noqa: E402

# Telemetry logs to stdout (Fly captures it); uvicorn doesn't configure app
# loggers, so give the root logger a handler.
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

DEFAULT_ORIGINS = (
    "http://localhost:3000,https://cvlinter.com,https://cv-linter.vercel.app"
)

app = FastAPI(title="Cvlinter API")
app.add_middleware(BodyLimit)

# Origins must match the browser's Origin header exactly, so strip whitespace
# and trailing slashes that would silently break CORS.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip().rstrip("/")
        for origin in os.environ.get("ALLOWED_ORIGINS", DEFAULT_ORIGINS).split(",")
        if origin.strip()
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)

for module in (parse, export, match, feedback, flag):
    app.include_router(module.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.exception_handler(ReadError)
async def read_error(_: Request, exc: ReadError) -> JSONResponse:
    """Parsing speaks in its own errors; this is where they become HTTP."""
    return JSONResponse(status_code=exc.status, content={"detail": exc.message})

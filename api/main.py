from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

# Secrets live in the repo-root .env; load it so `uvicorn main:app` just works.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from app.models import ParseResponse  # noqa: E402
from app.services.affinda_parser import get_parser
from app.services.mapper import map_resume
from app.services.parse_signals import detect_signals

app = FastAPI(title="Cvlinter API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


ALLOWED_EXTENSIONS = {".pdf", ".docx"}
MAX_FILE_SIZE = 10 * 1024 * 1024


@app.post("/parse")
async def parse_cv(file: UploadFile) -> ParseResponse:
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

    raw = await get_parser().parse_cv(content, file.filename or f"cv{extension}")
    response = map_resume(raw)
    response.parse_signals = detect_signals(raw, response)
    return response

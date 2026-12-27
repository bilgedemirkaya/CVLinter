"""Affinda parse service.

Wraps the official Affinda client: uploads a CV to our workspace with the
Resume Parser document type, returns the full document response as a dict.
Results are cached in memory by file hash — each parse costs a credit, and
during dev we upload the same files constantly.
"""

import asyncio
import datetime
import hashlib
import io
import json
import logging
import os
from pathlib import Path
from typing import Any

from affinda import AffindaAPI, TokenCredential
from azure.core.exceptions import (
    HttpResponseError,
    ServiceRequestError,
    ServiceResponseError,
)
from fastapi import HTTPException

from app.services.disk_cache import disk_cache_enabled

# Usually 10-30s. Past a minute the backup reader is the faster answer.
PARSE_TIMEOUT_SECONDS = 60.0
# Real Affinda calls a day (cache hits don't count), so a busy day can't
# drain the account; past it, read_cv hands uploads to our own reader.
# Counted per machine: prod runs one.
DAILY_CAP = int(os.environ.get("AFFINDA_DAILY_CAP", "50"))

logger = logging.getLogger("cvlinter.parser")

# What a visitor sees when the parser fails for a reason on OUR side (config,
# account, network). They can't act on Affinda's status code or our setting
# names, and the guess we used to show was wrong: on 2026-12-22 every 403 was
# blamed on "IDs from a different organization" while the real cause was the
# Affinda trial. The detail goes to the server log, the operator runs
# scripts/check_affinda.py.
PARSER_UNAVAILABLE = "We can't read CVs right now. Try again in a few minutes."


class AffindaParser:
    def __init__(self) -> None:
        missing = [
            name
            for name in ("AFFINDA_API_KEY", "AFFINDA_WORKSPACE_ID")
            if not os.environ.get(name)
        ]
        if missing:
            logger.error(
                "parser not configured: missing %s (repo-root .env locally, "
                "fly secrets in prod)",
                ", ".join(missing),
            )
            raise HTTPException(status_code=503, detail=PARSER_UNAVAILABLE)
        self.workspace = os.environ["AFFINDA_WORKSPACE_ID"]
        self.document_type = os.environ.get("AFFINDA_DOC_TYPE_ID") or None
        # In production we don't keep CVs in the Affinda workspace. Off by
        # default for dev, where re-fetching a document by id is useful.
        self.delete_after_parse = os.environ.get(
            "AFFINDA_DELETE_AFTER_PARSE", ""
        ).lower() in ("1", "true", "yes")
        self.client = AffindaAPI(
            credential=TokenCredential(token=os.environ["AFFINDA_API_KEY"]),
            base_url=os.environ.get("AFFINDA_BASE_URL", "https://api.affinda.com"),
        )
        # Parsed documents are large; keep only the most recent few in memory
        # (real traffic re-reads the same CV in quick succession, then never
        # again) and let the disk cache hold the rest.
        self._cache: dict[str, dict[str, Any]] = {}
        self._cache_max_entries = 8
        # Memory alone doesn't survive --reload restarts, and every lost cache
        # entry is a paid re-parse. A file per hash keeps dev credits intact.
        self._cache_dir = Path(os.environ.get("PARSE_CACHE_DIR", ".cache"))
        self._calls_today: tuple[datetime.date, int] = (_today(), 0)

    def _take_daily_slot(self) -> None:
        day, calls = self._calls_today
        if day != _today():
            day, calls = _today(), 0
        if calls >= DAILY_CAP:
            logger.warning("affinda daily cap of %s reached", DAILY_CAP)
            raise HTTPException(status_code=503, detail=PARSER_UNAVAILABLE)
        self._calls_today = (day, calls + 1)

    def _cache_get(self, file_hash: str) -> dict[str, Any] | None:
        if file_hash in self._cache:
            return self._cache[file_hash]
        if not disk_cache_enabled():
            return None
        path = self._cache_dir / f"{file_hash}.json"
        if path.exists():
            doc: dict[str, Any] = json.loads(path.read_text())
            self._cache_put_memory(file_hash, doc)
            return doc
        return None

    def _cache_put_memory(self, file_hash: str, doc: dict[str, Any]) -> None:
        while len(self._cache) >= self._cache_max_entries:
            # dicts iterate in insertion order: evict the oldest entry
            del self._cache[next(iter(self._cache))]
        self._cache[file_hash] = doc

    def _cache_put(self, file_hash: str, doc: dict[str, Any]) -> None:
        self._cache_put_memory(file_hash, doc)
        if not disk_cache_enabled():
            return
        try:
            self._cache_dir.mkdir(exist_ok=True)
            (self._cache_dir / f"{file_hash}.json").write_text(json.dumps(doc))
        except OSError:
            pass  # a read-only filesystem shouldn't break parsing

    async def parse_cv(self, file_bytes: bytes, filename: str) -> dict[str, Any]:
        """Parse a CV, returning the full Affinda document as a dict."""
        # Cache by file hash — re-uploading the same CV should NOT re-parse.
        file_hash = hashlib.sha256(file_bytes).hexdigest()
        if (cached := self._cache_get(file_hash)) is not None:
            return cached

        self._take_daily_slot()
        # The official client is sync (requests-based); keep it off the event loop.
        try:
            doc = await asyncio.wait_for(
                asyncio.to_thread(self._create_document, file_bytes, filename),
                timeout=PARSE_TIMEOUT_SECONDS,
            )
        except TimeoutError as exc:
            logger.error("affinda timed out after %ss", PARSE_TIMEOUT_SECONDS)
            raise HTTPException(
                status_code=504,
                detail="Reading your CV took too long. Try again in a minute.",
            ) from exc
        except HttpResponseError as exc:
            status = exc.status_code or 502
            # Never the key. The workspace and document type are identifiers,
            # and which ones were sent is exactly what the next person
            # debugging this needs to see.
            logger.error(
                "affinda refused create_document: status=%s workspace=%s "
                "document_type=%s body=%s. %s",
                status,
                self.workspace,
                self.document_type,
                _error_body(exc),
                _likely_cause(status),
            )
            raise HTTPException(status_code=503, detail=PARSER_UNAVAILABLE) from exc
        except (ServiceRequestError, ServiceResponseError) as exc:
            logger.error("could not reach affinda: %s", exc)
            raise HTTPException(status_code=503, detail=PARSER_UNAVAILABLE) from exc

        raw = _document_to_dict(doc)
        error_detail = (raw.get("error") or {}).get("errorDetail")
        if error_detail or (raw.get("meta") or {}).get("failed"):
            logger.warning("affinda could not parse a file: %s", error_detail)
            # this one is about the visitor's file, so it says so
            raise HTTPException(
                status_code=422,
                detail="We couldn't read this file. Export it again as a PDF "
                "or DOCX and try once more.",
            )

        self._cache_put(file_hash, raw)
        return raw

    def _create_document(self, file_bytes: bytes, filename: str) -> Any:
        buffer = io.BytesIO(file_bytes)
        # Without a name, the multipart layer sends the file as a plain text
        # field and Affinda rejects it with "Unable to decode the b64-encoded
        # file".
        buffer.name = filename
        return self.client.create_document(
            file=buffer,
            file_name=filename,
            workspace=self.workspace,
            document_type=self.document_type,
            wait=True,
            # NOT compact: the full response carries per-field confidence
            # metadata, which is how we detect mis-parses for the preview.
            compact=False,
            delete_after_parse=self.delete_after_parse,
        )


def _likely_cause(status: int) -> str:
    """Where to look first, for the log line. Not shown to visitors."""
    if status == 401:
        return "The key itself was rejected: check AFFINDA_API_KEY."
    if status in (403, 404):
        return (
            "The key works but creating the document was refused. Either the "
            "account can't create documents (trial ended, out of credits) or "
            "the workspace or document type belong to another organization. "
            "Run scripts/check_affinda.py to tell which."
        )
    return "Unexpected Affinda status."


def _error_body(exc: HttpResponseError) -> str:
    """Pull Affinda's error detail out of the response, falling back safely."""
    try:
        # azure-core's response stub doesn't declare .json(), but the runtime
        # response objects have it.
        json_of = getattr(exc.response, "json", None)
        body = json_of() if callable(json_of) else {}
        errors = body.get("errors")
        if isinstance(errors, list) and errors:
            return "; ".join(
                f"{e.get('attr') or 'request'}: {e.get('detail')}" for e in errors
            )
    except Exception:
        pass
    return exc.message


def _document_to_dict(doc: Any) -> dict[str, Any]:
    """Serialize the client's Document model to wire-format (camelCase) JSON."""
    if isinstance(doc, dict):
        return doc
    serialize = getattr(doc, "serialize", None)
    if callable(serialize):
        return serialize(keep_readonly=True)
    return doc.as_dict()


def _today() -> datetime.date:
    return datetime.datetime.now(datetime.UTC).date()


_parser: AffindaParser | None = None


def get_parser() -> AffindaParser:
    """Lazy singleton so a missing .env fails per-request, not at import."""
    global _parser
    if _parser is None:
        _parser = AffindaParser()
    return _parser

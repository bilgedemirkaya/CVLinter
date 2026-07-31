"""Affinda parse service.

Wraps the official Affinda client: uploads a CV to our workspace with the
Resume Parser document type, returns the full document response as a dict.
Results are cached in memory by file hash — each parse costs a credit, and
during dev we upload the same files constantly.
"""

import asyncio
import hashlib
import io
import json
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

PARSE_TIMEOUT_SECONDS = 180.0


class AffindaParser:
    def __init__(self) -> None:
        missing = [
            name
            for name in ("AFFINDA_API_KEY", "AFFINDA_WORKSPACE_ID")
            if not os.environ.get(name)
        ]
        if missing:
            raise HTTPException(
                status_code=503,
                detail=f"Server is missing {', '.join(missing)}. Add them to the "
                "repo-root .env and restart the API.",
            )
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

        # The official client is sync (requests-based); keep it off the event loop.
        try:
            doc = await asyncio.wait_for(
                asyncio.to_thread(self._create_document, file_bytes, filename),
                timeout=PARSE_TIMEOUT_SECONDS,
            )
        except TimeoutError as exc:
            raise HTTPException(
                status_code=504, detail="Affinda took too long to parse the CV."
            ) from exc
        except HttpResponseError as exc:
            status = exc.status_code or 502
            body = _error_body(exc)
            if status == 401:
                detail = "Affinda rejected our API key. Check AFFINDA_API_KEY in .env."
            elif status in (403, 404):
                # A valid key with the wrong ids gets 403/404, not 401 — say
                # so, and pass Affinda's own explanation through. (This
                # message once claimed "bad API key" and cost a debugging
                # session; the ids were from a different organization.)
                detail = (
                    f"Affinda refused the request ({status}): {body}. The key "
                    "is likely valid but AFFINDA_WORKSPACE_ID or "
                    "AFFINDA_DOC_TYPE_ID belong to a different organization."
                )
            else:
                detail = f"Affinda error ({status}): {body}"
            raise HTTPException(status_code=502, detail=detail) from exc
        except (ServiceRequestError, ServiceResponseError) as exc:
            raise HTTPException(
                status_code=502, detail=f"Could not reach Affinda: {exc}"
            ) from exc

        raw = _document_to_dict(doc)
        error_detail = (raw.get("error") or {}).get("errorDetail")
        if error_detail or (raw.get("meta") or {}).get("failed"):
            raise HTTPException(
                status_code=422,
                detail="Affinda could not parse this file: "
                f"{error_detail or 'unknown error'}",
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


_parser: AffindaParser | None = None


def get_parser() -> AffindaParser:
    """Lazy singleton so a missing .env fails per-request, not at import."""
    global _parser
    if _parser is None:
        _parser = AffindaParser()
    return _parser

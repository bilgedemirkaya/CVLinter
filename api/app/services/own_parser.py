"""Our own CV reader: text out of the file in code, fields sorted by one
Haiku call and checked by code (structure_cv.py). Returns the same document
shape as AffindaParser, so everything downstream is unchanged.

The backup when Affinda can't answer (read_cv.py), or the only reader with
PARSER=own. Affinda stays first until the side-by-side comparison
(scripts/compare_parsers.py) says ours is as good. ROADMAP 6m, 6n.
"""

import asyncio
import hashlib
import json
import logging
import os
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from app.services.affinda_parser import PARSER_UNAVAILABLE
from app.services.disk_cache import disk_cache_enabled
from app.services.extract import ExtractError, extract_text
from app.services.structure_cv import PROMPT_VERSION, build_document, classify

logger = logging.getLogger("cvlinter.own_parser")

PARSE_TIMEOUT_SECONDS = 90.0
_MEMORY_ENTRIES = 8


class OwnParser:
    def __init__(self) -> None:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            logger.error("own parser not configured: ANTHROPIC_API_KEY is not set")
            raise HTTPException(status_code=503, detail=PARSER_UNAVAILABLE)
        self._memory: dict[str, dict[str, Any]] = {}
        self._cache_dir = Path(os.environ.get("PARSE_CACHE_DIR", ".cache")) / "own"

    def _key(self, file_bytes: bytes) -> str:
        return hashlib.sha256(PROMPT_VERSION.encode() + file_bytes).hexdigest()

    def _cached(self, key: str) -> dict[str, Any] | None:
        if key in self._memory:
            return self._memory[key]
        path = self._cache_dir / f"{key}.json"
        if disk_cache_enabled() and path.exists():
            doc: dict[str, Any] = json.loads(path.read_text())
            return doc
        return None

    def _store(self, key: str, doc: dict[str, Any]) -> None:
        while len(self._memory) >= _MEMORY_ENTRIES:
            del self._memory[next(iter(self._memory))]
        self._memory[key] = doc
        if not disk_cache_enabled():
            return
        try:
            self._cache_dir.mkdir(parents=True, exist_ok=True)
            (self._cache_dir / f"{key}.json").write_text(json.dumps(doc))
        except OSError:
            pass  # a read-only filesystem shouldn't break parsing

    async def parse_cv(self, file_bytes: bytes, filename: str) -> dict[str, Any]:
        key = self._key(file_bytes)
        if (cached := self._cached(key)) is not None:
            return cached

        extension = Path(filename).suffix.lower()
        try:
            extracted = extract_text(file_bytes, extension)
        except ExtractError as exc:
            raise HTTPException(
                status_code=422,
                detail="We couldn't read this file. Export it again as a PDF "
                "or DOCX and try once more.",
            ) from exc

        if extracted.scanned or not extracted.text:
            # most hiring software can't read a scan either: say so
            doc: dict[str, Any] = {
                "data": {"rawText": extracted.text},
                "meta": {
                    "pages": [{"width": w} for w in extracted.page_widths],
                    "isOcrd": True,
                },
            }
            self._store(key, doc)
            return doc

        try:
            structure = await asyncio.wait_for(
                asyncio.to_thread(classify, extracted.text),
                timeout=PARSE_TIMEOUT_SECONDS,
            )
        except Exception as exc:
            logger.exception("own parser: field sorting failed")
            raise HTTPException(status_code=503, detail=PARSER_UNAVAILABLE) from exc

        doc = build_document(extracted, structure)
        self._store(key, doc)
        return doc


_parser: OwnParser | None = None


def get_own_parser() -> OwnParser:
    global _parser
    if _parser is None:
        _parser = OwnParser()
    return _parser

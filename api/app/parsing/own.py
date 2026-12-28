"""Our own CV reader: text out of the file in code, fields sorted by one
Haiku call and checked by code (structure.py). Returns the same document
shape as Affinda, so everything downstream is unchanged.

The backup when Affinda can't answer (read.py), or the only reader with
PARSER=own. Affinda stays first until the side-by-side comparison
(scripts/compare_parsers.py) says ours is as good. docs/history.md 6m, 6n.
"""

import asyncio
import logging
import os
from pathlib import Path
from typing import Any

from app.cache import cache_key, cached, store
from app.claude import ClaudeError
from app.parsing.errors import unavailable, unreadable
from app.parsing.extract import ExtractError, extract_text
from app.parsing.structure import PROMPT_VERSION, build_document, classify

logger = logging.getLogger("cvlinter.own_parser")


async def parse_cv(file_bytes: bytes, filename: str) -> dict[str, Any]:
    key = cache_key(PROMPT_VERSION.encode() + file_bytes)
    hit: dict[str, Any] | None = cached("own", key)
    if hit is not None:
        return hit
    if not os.environ.get("ANTHROPIC_API_KEY"):
        logger.error("own parser not configured: ANTHROPIC_API_KEY is not set")
        raise unavailable()

    try:
        # pdfplumber is slow and blocking: keep it off the event loop
        extracted = await asyncio.to_thread(
            extract_text, file_bytes, Path(filename).suffix.lower()
        )
    except ExtractError as exc:
        raise unreadable() from exc

    if extracted.scanned or not extracted.text:
        # most hiring software can't read a scan either: say so
        doc: dict[str, Any] = {
            "data": {"rawText": extracted.text},
            "meta": {
                "pages": [{"width": w} for w in extracted.page_widths],
                "isOcrd": True,
            },
        }
    else:
        try:
            structure = await classify(extracted.text)
        except ClaudeError as exc:
            logger.error("own parser: field sorting failed: %s", exc)
            raise unavailable() from exc
        doc = build_document(extracted, structure)

    store("own", key, doc)
    return doc

"""Our own CV reader: text out of the file in code, fields sorted by one
Haiku call and checked by code (structure.py). Returns the same document
shape as Affinda, so everything downstream is unchanged.

The backup when Affinda can't answer (read.py), or the only reader with
PARSER=own. Affinda stays first until the side-by-side comparison
(scripts/compare_parsers.py) says ours is as good. ROADMAP 6m, 6n.
"""

import asyncio
import logging
import os
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from app.cache import cache_key, cached, store
from app.parsing.affinda import PARSER_UNAVAILABLE, UNREADABLE_FILE
from app.parsing.extract import ExtractError, extract_text
from app.parsing.structure import PROMPT_VERSION, build_document, classify

logger = logging.getLogger("cvlinter.own_parser")

PARSE_TIMEOUT_SECONDS = 90.0


async def parse_cv(file_bytes: bytes, filename: str) -> dict[str, Any]:
    key = cache_key(PROMPT_VERSION.encode() + file_bytes)
    hit: dict[str, Any] | None = cached("own", key)
    if hit is not None:
        return hit
    if not os.environ.get("ANTHROPIC_API_KEY"):
        logger.error("own parser not configured: ANTHROPIC_API_KEY is not set")
        raise HTTPException(status_code=503, detail=PARSER_UNAVAILABLE)

    try:
        extracted = extract_text(file_bytes, Path(filename).suffix.lower())
    except ExtractError as exc:
        raise HTTPException(status_code=422, detail=UNREADABLE_FILE) from exc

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
            structure = await asyncio.wait_for(
                asyncio.to_thread(classify, extracted.text),
                timeout=PARSE_TIMEOUT_SECONDS,
            )
        except Exception as exc:
            logger.exception("own parser: field sorting failed")
            raise HTTPException(status_code=503, detail=PARSER_UNAVAILABLE) from exc
        doc = build_document(extracted, structure)

    store("own", key, doc)
    return doc

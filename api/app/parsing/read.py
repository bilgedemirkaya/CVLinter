"""Which parser reads an upload: Affinda first, our own reader as backup.

Affinda is the tested default. When it can't answer (out of credits,
refused, unreachable, too slow, or over today's cap) our own reader takes
the upload, so a visitor gets a report instead of an error. ROADMAP 6n.
"""

import logging
import os
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from app.models import Reader
from app.parsing import affinda, own
from app.parsing.letters import misread_words, repair_doc

logger = logging.getLogger("cvlinter.read_cv")


async def read_cv(content: bytes, filename: str) -> tuple[dict[str, Any], Reader]:
    """The parsed document, with letters the PDF's fonts misname put right,
    and which parser produced it ("affinda" or "own")."""
    doc, parser = await _parse(content, filename)
    words = misread_words(content, Path(filename).suffix.lower())
    if not words:
        return doc, parser
    fixed = repair_doc(doc, words)
    # kept for the finding that tells the user other software misreads them
    fixed.setdefault("meta", {})["misreadWords"] = words
    return fixed, parser


async def _parse(content: bytes, filename: str) -> tuple[dict[str, Any], Reader]:
    if os.environ.get("PARSER") == "own":
        return await own.parse_cv(content, filename), "own"
    try:
        return await affinda.parse_cv(content, filename), "affinda"
    except HTTPException as exc:
        # the reason is already logged by the parser; never the CV
        logger.warning("affinda failed (status=%s), using own parser", exc.status_code)
    return await own.parse_cv(content, filename), "own"

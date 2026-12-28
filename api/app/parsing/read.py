"""Which parser reads an upload: Affinda first, our own reader as backup.

Affinda is the tested default. When it can't answer (out of credits,
refused, unreachable, too slow, or over today's cap) our own reader takes
the upload, so a visitor gets a report instead of an error. docs/history.md 6n.

Whichever reader ran, three things come from the file itself: letters its
fonts misname (letters.py), how many columns each page has (layout.py) and
its own bullet lines (bullets.py), to catch bullets the parser joined or cut.
"""

import asyncio
import logging
import os
from pathlib import Path
from typing import Any

from app.models import Reader
from app.parsing import affinda, own
from app.parsing.bullets import file_bullet_lines
from app.parsing.errors import ReadError
from app.parsing.layout import column_counts
from app.parsing.letters import misread_words, repair_doc

logger = logging.getLogger("cvlinter.read_cv")


async def read_cv(content: bytes, filename: str) -> tuple[dict[str, Any], Reader]:
    """The parsed document, with letters the PDF's fonts misname put right
    and each page's column count, and which parser produced it ("affinda"
    or "own"). A new document: the parser's cached one is left as it was."""
    doc, parser = await _parse(content, filename)
    extension = Path(filename).suffix.lower()
    # pdfplumber is slow and blocking: keep it off the event loop
    words = await asyncio.to_thread(misread_words, content, extension)
    columns = await asyncio.to_thread(column_counts, content, extension)
    bullets = await asyncio.to_thread(file_bullet_lines, content, extension)
    if not (words or columns or bullets):
        return doc, parser
    if words:
        doc = repair_doc(doc, words)
    meta = dict(doc.get("meta") or {})
    if words:
        # kept for the finding that tells the user other software misreads them
        meta["misreadWords"] = words
    if columns:
        meta["columns"] = columns  # the two-column check reads this
    if bullets:
        meta["fileBullets"] = bullets  # the misread-bullets check reads this
    return {**doc, "meta": meta}, parser


async def _parse(content: bytes, filename: str) -> tuple[dict[str, Any], Reader]:
    if os.environ.get("PARSER") == "own":
        return await own.parse_cv(content, filename), "own"
    try:
        return await affinda.parse_cv(content, filename), "affinda"
    except ReadError as exc:
        # the reason is already logged by the parser; never the CV
        logger.warning("affinda failed (status=%s), using own parser", exc.status)
    return await own.parse_cv(content, filename), "own"

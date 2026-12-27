"""Which parser reads an upload: Affinda first, our own reader as backup.

Affinda is the tested default. When it can't answer (out of credits,
refused, unreachable, too slow, or over today's cap) our own reader takes
the upload, so a visitor gets a report instead of an error. ROADMAP 6n.
"""

import logging
import os
from typing import Any

from fastapi import HTTPException

from app.services.affinda_parser import get_parser
from app.services.own_parser import get_own_parser

logger = logging.getLogger("cvlinter.read_cv")


async def read_cv(content: bytes, filename: str) -> tuple[dict[str, Any], str]:
    """The parsed document and which parser produced it ("affinda" or "own")."""
    if os.environ.get("PARSER") == "own":
        return await get_own_parser().parse_cv(content, filename), "own"
    try:
        return await get_parser().parse_cv(content, filename), "affinda"
    except HTTPException as exc:
        # the reason is already logged by the parser; never the CV
        logger.warning("affinda failed (status=%s), using own parser", exc.status_code)
    return await get_own_parser().parse_cv(content, filename), "own"

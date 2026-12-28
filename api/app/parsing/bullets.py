"""The CV's own bullet points, read straight from the file's text.

Hiring software sees bullets the way the parser returns them. Comparing
those with the bullet lines in the file shows when the parser joined
several bullets into one or cut one in the middle (docs/history.md 6t).
"""

import re

from app.parsing.extract import ExtractError, extract_text

# A line that opens with one of these is a new bullet.
_BULLET_START = re.compile(r"^\s*(?:[•●▪■◦‣∙⁃]|[-*–]\s)\s*")
_YEAR = re.compile(r"\b(19|20)\d{2}\b|\bpresent\b", re.IGNORECASE)
_SENTENCE_END = re.compile(r"[.!?]$")

# Fewer bullet lines than this and the file has no bullet glyphs to go by.
MIN_FILE_BULLETS = 3


def _continues(bullet: str, line: str) -> bool:
    """Does a line without a bullet glyph carry on the bullet above it, or
    start something new (a job header, a heading)?"""
    if not line[:1].isupper():
        return True  # "views", "and 40% fewer": the rest of a sentence
    if _SENTENCE_END.search(bullet) or _YEAR.search(line):
        return False  # a new sentence after a full stop, or a dated header
    # a capitalised wrap ("Postgres materialized views") is longer than a
    # heading ("Technical Skills") or ends the sentence
    return len(line.split()) >= 3 or bool(_SENTENCE_END.search(line))


def bullet_lines(text: str) -> list[str]:
    """Each bullet in the file's text, with its wrapped lines joined. Empty
    when the file has too few bullet glyphs to compare against."""
    bullets: list[str] = []
    current: str | None = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if _BULLET_START.match(line):
            if current:
                bullets.append(current)
            current = _BULLET_START.sub("", line).strip()
        elif current is not None and _continues(current, line):
            current = f"{current} {line}"
        else:
            if current:
                bullets.append(current)
            current = None
    if current:
        bullets.append(current)
    return bullets if len(bullets) >= MIN_FILE_BULLETS else []


def file_bullet_lines(content: bytes, extension: str) -> list[str]:
    """bullet_lines for an uploaded file; empty when it can't be read."""
    try:
        return bullet_lines(extract_text(content, extension).text)
    except ExtractError:
        return []

"""Whether a PDF page sets its text in one column or two side by side.

Two columns are the layout that most often trips hiring software: a reader
that goes line by line across the page mixes the columns together. We find
the gap between the columns from where the words sit, so the two-column
check rests on the file itself, and our own reader reads each column top
to bottom instead of across.

A line running across the gap is allowed only at the top (a name or
contact line over both columns) and the very bottom (a footer). A CV with
dates set on the right of each job line isn't two columns: its bullets run
across the page, and a side where nearly every line holds a year is a
strip of dates, not a column of text.
"""

import io
import logging
import re
from typing import Any

from pydantic import BaseModel

logger = logging.getLogger("cvlinter.layout")

MIN_GAP = 12.0  # points; a narrower gap is just space between words
GAP_RANGE = (0.2, 0.8)  # where a column gap can sit, as a share of page width
HEADER_SHARE = 0.3  # lines across the gap allowed in the top 30% of the text
FOOTER_SHARE = 0.08  # and in the bottom 8%
MIN_COLUMN_LINES = 6  # each side needs this many lines to count as a column
MIN_COLUMN_WORDS = 0.05  # and this share of the words below the header
DATE_STRIP_SHARE = 0.6  # a side with a year on this share of its lines is dates
LINE_TOLERANCE = 3.0  # points; words this close vertically share a line
_YEAR = re.compile(r"(?:19|20)\d{2}")


class Columns(BaseModel):
    """A two-column page: the header above both columns, the columns split
    at `split`, and the footer below them. Coordinates in points."""

    header_bottom: float
    split: float
    footer_top: float


def _lines(words: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    lines: list[list[dict[str, Any]]] = []
    for word in sorted(words, key=lambda w: (w["top"], w["x0"])):
        if lines and abs(lines[-1][0]["top"] - word["top"]) <= LINE_TOLERANCE:
            lines[-1].append(word)
        else:
            lines.append([word])
    return lines


def _sides(
    body: list[list[dict[str, Any]]], x: float
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    words = [w for line in body for w in line]
    return words, [w for w in words if w["x1"] < x], [w for w in words if w["x0"] > x]


def _is_column(side: list[dict[str, Any]], words: list[dict[str, Any]]) -> bool:
    side_lines: dict[int, str] = {}
    for w in side:
        key = round(w["top"] / LINE_TOLERANCE)
        side_lines[key] = side_lines.get(key, "") + " " + w["text"]
    if len(side_lines) < MIN_COLUMN_LINES:
        return False
    if len(side) < MIN_COLUMN_WORDS * len(words):
        return False
    dated = sum(1 for text in side_lines.values() if _YEAR.search(text))
    return dated < DATE_STRIP_SHARE * len(side_lines)


def _columns_at(
    x: float, lines: list[list[dict[str, Any]]], top: float, height: float
) -> Columns | None:
    """The two columns if a gap at `x` splits the page, else None."""
    header_limit = top + height * HEADER_SHARE
    footer_limit = top + height * (1 - FOOTER_SHARE)
    header_bottom, footer_top = top - 1, top + height + 1
    body: list[list[dict[str, Any]]] = []
    for line in lines:
        crosses = any(w["x0"] - 1 <= x <= w["x1"] + 1 for w in line)
        line_top = line[0]["top"]
        if not crosses:
            body.append(line)
        elif line_top <= header_limit:
            header_bottom = max(header_bottom, max(w["bottom"] for w in line))
        elif line_top >= footer_limit:
            footer_top = min(footer_top, line_top)
        else:
            return None  # a line runs across the gap mid-page: one column
    body = [ln for ln in body if header_bottom < ln[0]["top"] < footer_top]
    words, left, right = _sides(body, x)
    if not left or not right:
        return None
    # a centered name can sit over one column without crossing the gap: the
    # lines above where the later column starts are the header too
    later = max(min(w["top"] for w in left), min(w["top"] for w in right))
    # only lines that end before it starts: a big name beside the first
    # heading is part of its column, and a header boundary through that
    # heading would drop it from both parts of the page
    above = [w for w in words if w["bottom"] <= later]
    if above and later <= header_limit:
        header_bottom = max(header_bottom, max(w["bottom"] for w in above))
        body = [ln for ln in body if ln[0]["top"] > header_bottom]
        words, left, right = _sides(body, x)
    if not (_is_column(left, words) and _is_column(right, words)):
        return None
    return Columns(header_bottom=header_bottom, split=x, footer_top=footer_top)


def find_columns(page: Any) -> Columns | None:
    """The column split of one pdfplumber page, or None for one column."""
    words = page.extract_words()
    if len(words) < 2 * MIN_COLUMN_LINES:
        return None
    lines = _lines(words)
    top = min(w["top"] for w in words)
    height = max(w["bottom"] for w in words) - top
    width = float(page.width)

    xs = [
        width * GAP_RANGE[0] + i
        for i in range(int(width * GAP_RANGE[1] - width * GAP_RANGE[0]) + 1)
    ]
    found = {x: _columns_at(x, lines, top, height) for x in xs}
    splits_at = [c.header_bottom for c in found.values() if c]
    if not splits_at:
        return None
    # A split through a sidebar's top lines also "works": those lines just
    # become header. Only the splits with the shallowest header are the
    # real gap; the rest cut into a column (2026-12-28, made-up sidebar CV
    # read its first six lines across both columns).
    shallowest = min(splits_at) + LINE_TOLERANCE

    # the widest run of positions where a gap splits the page
    best: tuple[float, float] | None = None
    run_start: float | None = None
    for x in [*xs, xs[-1] + 1]:
        columns = found.get(x)
        splits = columns is not None and columns.header_bottom <= shallowest
        if splits and run_start is None:
            run_start = x
        elif not splits and run_start is not None:
            if best is None or x - run_start > best[1] - best[0]:
                best = (run_start, x - 1)
            run_start = None
    if best is None or best[1] - best[0] < MIN_GAP:
        return None
    return _columns_at((best[0] + best[1]) / 2, lines, top, height)


def page_text(page: Any) -> str:
    """The page's text, each column read top to bottom on a two-column page."""
    columns = find_columns(page)
    if columns is None:
        return str(page.extract_text() or "")
    width, height = float(page.width), float(page.height)
    header, footer = columns.header_bottom + 1, columns.footer_top - 1
    boxes = [
        (0, 0, width, header),
        (0, header, columns.split, footer),
        (columns.split, header, width, footer),
        (0, footer, width, height),
    ]
    parts = (page.within_bbox(box).extract_text() or "" for box in boxes)
    return "\n".join(part for part in parts if part.strip())


def column_counts(content: bytes, extension: str) -> list[int]:
    """1 or 2 for each page of a PDF; empty for anything else, or a PDF we
    can't read. A layout read is a bonus, never a reason a parse fails."""
    if extension != ".pdf":
        return []
    import pdfplumber

    try:
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            return [2 if find_columns(page) else 1 for page in pdf.pages]
    except Exception as exc:  # pdfminer raises many types on odd files
        logger.warning("layout read skipped: %s", type(exc).__name__)
        return []

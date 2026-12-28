"""Pull the text out of a CV file, the first thing any hiring software does.

PDF through pdfplumber (each column top to bottom on a two-column page,
see layout.py), Word through python-docx. No AI, no network, no cost. A
PDF with no text layer is a scan: we report it instead of reading it, since
most hiring software can't read one either.
"""

import io
import logging

from pydantic import BaseModel

from app.parsing.layout import page_text

logger = logging.getLogger("cvlinter.extract")

# A page with fewer characters than this has no real text layer.
MIN_CHARS_PER_PAGE = 40


class Extracted(BaseModel):
    text: str
    page_widths: list[float]  # one per page, in points; empty for Word files
    scanned: bool  # a PDF whose pages carry (almost) no text


class ExtractError(Exception):
    """The file couldn't be opened as the type it claims to be."""


def _pdf(content: bytes) -> Extracted:
    import pdfplumber

    try:
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            pages = [(page_text(page), float(page.width)) for page in pdf.pages]
    except Exception as exc:  # pdfminer raises many types on a broken file
        raise ExtractError("not a readable PDF") from exc
    text = "\n".join(t for t, _ in pages).strip()
    scanned = bool(pages) and len(text) < MIN_CHARS_PER_PAGE * len(pages)
    return Extracted(text=text, page_widths=[w for _, w in pages], scanned=scanned)


def _docx(content: bytes) -> Extracted:
    import docx

    try:
        document = docx.Document(io.BytesIO(content))
    except Exception as exc:  # python-docx raises zipfile/KeyError on junk
        raise ExtractError("not a readable Word file") from exc
    lines = [p.text for p in document.paragraphs]
    # CVs built in Word often put sections in tables: read them row by row
    for table in document.tables:
        for row in table.rows:
            lines.extend(cell.text for cell in row.cells)
    text = "\n".join(line for line in lines if line.strip())
    return Extracted(text=text, page_widths=[], scanned=False)


def extract_text(content: bytes, extension: str) -> Extracted:
    if extension == ".pdf":
        return _pdf(content)
    if extension == ".docx":
        return _docx(content)
    raise ExtractError(f"unsupported file type {extension}")

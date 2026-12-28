"""Letters a PDF's font names one way and maps for text readers another.

A font in a PDF can say twice which letter a code draws: by glyph name in
its encoding ("code 33 is Scedilla") and in the table text readers use (its
ToUnicode map). Some LaTeX setups write the table for a different encoding
than the font uses, so the table says "!" where the page shows "Ş". Every
text reader trusts the table: pdfplumber, Affinda and hiring software all
read "AY!E" for "AYŞE" (a real CV, 2026-12-27).

We read the glyph name instead, but only where the two disagree in the one
clear way: the name is a single letter and the table gives a single
non-letter, used by no other code in that font.

The other LaTeX misread: pdflatex with its default font encoding draws "ç"
as a "c" with a separate cedilla glyph laid over it, and text readers get
both: a name came out with a lone cedilla next to its "c" (a real CV,
2026-12-28). Where an accent glyph sits on a letter of the same word, we
join the two.

Each repair is a whole word, applied to every string the parser returned,
and reported to the user, because other software will still read it wrong.
"""

import io
import logging
import re
import unicodedata
from typing import Any

import pdfplumber
from pdfminer.encodingdb import name2unicode
from pdfminer.pdffont import PDFType1Font
from pdfminer.pdfinterp import PDFResourceManager
from pdfminer.pdftypes import resolve1
from pdfminer.psparser import literal_name

logger = logging.getLogger("cvlinter.letters")

# accent glyphs that stand alone -> the combining mark that joins a letter
ACCENTS = {
    "\u00b8": "\u0327",  # cedilla: ç ş
    "\u00a8": "\u0308",  # diaeresis: ü ö
    "\u00b4": "\u0301",  # acute: é
    "\u02c6": "\u0302",  # circumflex: â
    "\u02dc": "\u0303",  # tilde: ñ
    "\u02d8": "\u0306",  # breve: ğ
    "\u02c7": "\u030c",  # caron: č
    "\u02d9": "\u0307",  # dot above: ż
    "\u02da": "\u030a",  # ring: å
    "\u02dd": "\u030b",  # double acute: ő
    "\u02db": "\u0328",  # ogonek: ą
    "\u00af": "\u0304",  # macron: ā
}


def _font_repairs(spec: dict[str, Any]) -> dict[str, str]:
    """For one font: the wrong character text readers get -> the letter the
    font actually draws."""
    encoding = resolve1(spec.get("Encoding"))
    if not isinstance(encoding, dict) or "ToUnicode" not in spec:
        return {}
    names: dict[int, str] = {}
    code = 0
    for item in resolve1(encoding.get("Differences")) or []:
        if isinstance(item, int):
            code = item
        else:
            names[code] = literal_name(item)
            code += 1
    if not names:
        return {}

    table = PDFType1Font(PDFResourceManager(), spec).unicode_map
    if table is None:
        return {}
    read_as: dict[int, str] = dict(table.cid2unichr)
    repairs: dict[str, str] = {}
    for code, name in names.items():
        try:
            drawn = name2unicode(name)
        except KeyError:
            continue
        got = read_as.get(code)
        if (
            got
            and len(got) == 1
            and len(drawn) == 1
            and drawn.isalpha()
            and not got.isalpha()
            and list(read_as.values()).count(got) == 1
        ):
            repairs[got] = drawn
    return repairs


def join_accents(word: dict[str, Any]) -> str | None:
    """A pdfplumber word (with its chars) whose loose accent glyphs sit on
    its letters, spelled with the accented letters. None when it has no
    loose accent, or one that sits on no single letter: an apostrophe typed
    as an acute accent sits between letters, not on one."""
    chars = word["chars"]
    letters = [c for c in chars if c["text"] not in ACCENTS]
    marks: list[str] = [""] * len(letters)
    for char in chars:
        mark = ACCENTS.get(char["text"])
        if mark is None:
            continue
        center = (char["x0"] + char["x1"]) / 2
        under = [
            i
            for i, c in enumerate(letters)
            if c["text"].isalpha() and c["x0"] < center < c["x1"]
        ]
        if not under:
            return None
        # glyphs can overlap a little: the letter whose middle is closest
        nearest = min(
            under,
            key=lambda i: abs((letters[i]["x0"] + letters[i]["x1"]) / 2 - center),
        )
        marks[nearest] += mark
    if not any(marks):
        return None
    joined = []
    for letter, mark in zip(letters, marks, strict=True):
        composed = unicodedata.normalize("NFC", letter["text"] + mark)
        if len(composed) != len(letter["text"]):
            return None  # no single letter carries this accent
        joined.append(composed)
    return "".join(joined)


def misread_words(content: bytes, extension: str) -> dict[str, str]:
    """Each word a text reader gets wrong in this PDF -> the word as printed.
    Empty for anything that isn't a PDF, has no such font, or can't be read:
    a repair is a bonus, never a reason for a parse to fail."""
    if extension != ".pdf":
        return {}
    try:
        return _misread_words(content)
    except Exception as exc:  # pdfminer raises many types on odd files
        logger.warning("letter check skipped: %s", type(exc).__name__)
        return {}


def _misread_words(content: bytes) -> dict[str, str]:
    words: dict[str, str] = {}
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        for page in pdf.pages:
            for word in page.extract_words(return_chars=True):
                if joined := join_accents(word):
                    words[word["text"]] = joined
            resources = resolve1(page.page_obj.resources) or {}
            fonts = resolve1(resources.get("Font")) or {}
            by_font: dict[str, dict[str, str]] = {}
            for ref in fonts.values():
                spec = resolve1(ref)
                repairs = _font_repairs(spec)
                if repairs:
                    by_font[str(literal_name(spec.get("BaseFont")))] = repairs
            if not by_font:
                continue
            before = page.extract_words()
            for char in page.chars:
                fixed = by_font.get(char["fontname"], {}).get(char["text"])
                if fixed:
                    char["text"] = fixed
            # same characters in the same places, so the words line up
            after = page.extract_words()
            for old, new in zip(before, after, strict=True):
                if old["text"] != new["text"]:
                    words[old["text"]] = new["text"]
    return words


def _repair_text(text: str, words: dict[str, str]) -> str:
    for wrong, right in words.items():
        # a parser may put a space beside a loose accent (Affinda did)
        pattern = re.compile(
            "".join(
                rf"\s?{re.escape(ch)}\s?" if ch in ACCENTS else re.escape(ch)
                for ch in wrong
            ),
            re.IGNORECASE,
        )
        text = pattern.sub(lambda m: _same_case(m.group(0), right), text)  # noqa: B023
    return text


def _same_case(seen: str, right: str) -> str:
    """The parser may have re-cased a name ("AY!E" -> "Ay!e")."""
    if seen.isupper():
        return right.upper()
    if seen[:1].isupper():
        return right[:1].upper() + right[1:].lower()
    return right.lower()


def repair_doc(doc: Any, words: dict[str, str]) -> Any:
    """A copy of the parsed document with every misread word put right."""
    if isinstance(doc, str):
        return _repair_text(doc, words)
    if isinstance(doc, dict):
        return {key: repair_doc(value, words) for key, value in doc.items()}
    if isinstance(doc, list):
        return [repair_doc(item, words) for item in doc]
    return doc

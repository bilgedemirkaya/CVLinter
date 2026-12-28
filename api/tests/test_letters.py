"""Letters a PDF's font maps wrong for text readers.

The misread that started this: a LaTeX CV whose name, AYŞE, every reader
(pdfplumber, Affinda, hiring software) got as "AY!E", because the font
names code 33 "Scedilla" while its ToUnicode table says "!" (2026-12-27).
"""

import asyncio

from pdfminer.pdftypes import PDFStream
from pdfminer.psparser import LIT

from app.checks.parse_signals import detect_signals
from app.parsing import read
from app.parsing.letters import _font_repairs, join_accents, misread_words, repair_doc
from app.parsing.mapper import map_resume


def _font(differences: list, table: str) -> dict:
    cmap = (
        "/CIDInit /ProcSet findresource begin 12 dict begin begincmap\n"
        "/CMapName /Adobe-Identity-UCS def /CMapType 2 def\n"
        "1 begincodespacerange <00><FF> endcodespacerange\n"
        f"{table}\nendcmap CMapName currentdict /CMap defineresource pop end end"
    )
    return {
        "Type": LIT("Font"),
        "Subtype": LIT("Type1"),
        "BaseFont": LIT("AAAAAC+LMRoman12-Bold"),
        "Encoding": {"Type": LIT("Encoding"), "Differences": differences},
        "ToUnicode": PDFStream({}, cmap.encode()),
    }


def test_letter_the_table_calls_punctuation_is_repaired():
    spec = _font([33, LIT("Scedilla")], "1 beginbfchar <21><0021> endbfchar")
    assert _font_repairs(spec) == {"!": "Ş"}


def test_only_the_clear_case_is_repaired():
    # a letter read as another letter: could be a real encoding choice
    letter = _font([65, LIT("Scedilla")], "1 beginbfchar <41><0041> endbfchar")
    assert _font_repairs(letter) == {}
    # the font draws punctuation: nothing is wrong
    punct = _font([33, LIT("exclam")], "1 beginbfchar <21><0021> endbfchar")
    assert _font_repairs(punct) == {}
    # "!" also comes from another code: every "!" can't be the letter
    shared = _font(
        [33, LIT("Scedilla")], "2 beginbfchar <21><0021> <22><0021> endbfchar"
    )
    assert _font_repairs(shared) == {}


def test_repair_keeps_the_parsers_casing_and_other_punctuation():
    doc = {"data": {"name": {"raw": "Ay!e Demir"}, "rawText": "AY!E DEMIR\nHi!"}}
    fixed = repair_doc(doc, {"AY!E": "AYŞE"})
    assert fixed["data"]["name"]["raw"] == "Ayşe Demir"
    assert fixed["data"]["rawText"] == "AYŞE DEMIR\nHi!"
    assert doc["data"]["rawText"].startswith("AY!E")  # the original is untouched


def test_unreadable_or_non_pdf_files_never_fail_the_parse():
    assert misread_words(b"not a pdf", ".pdf") == {}
    assert misread_words(b"PK\x03\x04", ".docx") == {}


def test_read_cv_repairs_the_parse_and_the_user_is_told(monkeypatch):
    cached = {"data": {"name": {"raw": "AY!E DEMIR"}, "rawText": "AY!E DEMIR"}}

    async def affinda(content, filename):
        return cached

    monkeypatch.setattr(read.affinda, "parse_cv", affinda)
    monkeypatch.setattr(read, "misread_words", lambda c, e: {"AY!E": "AYŞE"})
    doc, used = asyncio.run(read.read_cv(b"%PDF", "cv.pdf"))

    assert used == "affinda"
    assert doc["data"]["rawText"] == "AYŞE DEMIR"
    assert cached["data"]["rawText"] == "AY!E DEMIR"  # the cache keeps the original

    findings = [
        f for f in detect_signals(doc, map_resume(doc)) if f.rule == "misread-letters"
    ]
    assert len(findings) == 1
    assert findings[0].message == 'Software reads "AY!E" where your CV shows "AYŞE".'
    assert findings[0].detected_value == "AYŞE"


def _word(*chars: tuple[str, float, float]) -> dict:
    """A pdfplumber word: each char as (text, x0, x1)."""
    return {
        "text": "".join(c for c, _, _ in chars),
        "chars": [{"text": c, "x0": x0, "x1": x1} for c, x0, x1 in chars],
    }


def test_an_accent_drawn_apart_from_its_letter_is_joined_to_it():
    """pdflatex draws "ç" as "c" with a cedilla glyph laid over it, and text
    readers got the name with a loose cedilla (a real CV, 2026-12-28).
    The glyph can come before or after its letter in the text."""
    cedilla, diaeresis = "\u00b8", "\u00a8"
    before = _word(("a", 0, 5), ("n", 5, 10), (cedilla, 10, 15), ("c", 10, 15))
    assert join_accents(before) == "anç"
    after = _word(("G", 0, 7), ("u", 7, 12), (diaeresis, 7.2, 11.8), ("l", 12, 15))
    assert join_accents(after) == "Gül"


def test_an_accent_between_letters_is_left_alone():
    """An apostrophe typed as an acute accent sits between letters, on none."""
    acute = "\u00b4"
    word = _word(("n", 0, 5), (acute, 5, 7), ("t", 7, 10))
    assert join_accents(word) is None
    assert join_accents(_word(("a", 0, 5), ("b", 5, 10))) is None


def test_the_repair_finds_the_word_when_a_parser_spaced_the_accent():
    """Affinda read the cedilla, then a space, then the letter."""
    wrong = "S\u00b8ahin"
    doc = {"data": {"employer": {"raw": "S\u00b8 ahin Lab"}}}
    assert repair_doc(doc, {wrong: "Şahin"})["data"]["employer"]["raw"] == "Şahin Lab"


def test_read_cv_records_the_column_count(monkeypatch):
    cached = {"data": {"rawText": "Jane"}, "meta": {"pages": [{"width": 600}]}}

    async def affinda(content, filename):
        return cached

    monkeypatch.setattr(read.affinda, "parse_cv", affinda)
    monkeypatch.setattr(read, "misread_words", lambda c, e: {})
    monkeypatch.setattr(read, "column_counts", lambda c, e: [2])
    doc, _ = asyncio.run(read.read_cv(b"%PDF", "cv.pdf"))

    assert doc["meta"] == {"pages": [{"width": 600}], "columns": [2]}
    assert "columns" not in cached["meta"]  # the cache keeps the original

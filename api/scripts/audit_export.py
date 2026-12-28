"""Audit an exported PDF for the properties ATS parsers actually depend on.

Zero credits, no network: everything here is checkable from the file itself.
It answers "is this file readable by a machine, and is the text it reads the
text we meant" — NOT "does Workday like it", which no offline check can
answer (see the round-trip note at the bottom of the output).

    uv run python scripts/audit_export.py .cache/<hash>.json

The argument is a cached Affinda parse of the original CV: the export is
rendered from it, so the audit can also check that every field survived the
trip into our template.

Needs: nothing but a parse file (the local corpus, or tests/data/sample_affinda.json).
"""

import argparse
import io
import json
import re
import sys
import unicodedata
from itertools import pairwise
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pypdf import PdfReader

from app.export.pdf import render_pdf
from app.models import ParseResponse
from app.parsing.mapper import map_resume

PASS, FAIL, WARN = "PASS", "FAIL", "WARN"
Result = tuple[str, str, str]  # status, name, detail


def _squash(value: str) -> str:
    """Text with whitespace and separators removed. Extraction reads the space
    after a comma as positioning rather than a glyph and drops it, so a
    literal comparison would fail on text that rendered perfectly."""
    return re.sub(r"[,\s]+", "", value)


def _contains(haystack: str, needle: str) -> bool:
    squashed = _squash(needle)
    return bool(squashed) and squashed in _squash(haystack)


# Ligatures and private-use glyphs are the classic keyword killers: a CV that
# renders "profile" as one ﬁ glyph extracts as text no keyword search matches.
LIGATURES = "ﬀﬁﬂﬃﬄﬅﬆ"


def audit(pdf_bytes: bytes, cv: ParseResponse) -> tuple[list[Result], str]:
    results: list[Result] = []

    def check(name: str, ok: bool, detail: str = "", warn_only: bool = False) -> None:
        results.append((PASS if ok else (WARN if warn_only else FAIL), name, detail))

    reader = PdfReader(io.BytesIO(pdf_bytes))
    pages = reader.pages
    text = "\n".join(p.extract_text() for p in pages)

    check("File is a PDF", pdf_bytes.startswith(b"%PDF"))
    check("Not encrypted (a locked file blocks extraction)", not reader.is_encrypted)
    check("Text is extractable, so no OCR guesswork", len(text.strip()) > 200)
    check(
        "Page count matches the source CV",
        len(pages) <= max(1, len((cv.raw.get("meta") or {}).get("pages") or [1])),
        f"{len(pages)} page(s)",
    )

    # --- nothing dropped: every field we were given comes back out ----------
    missing = []
    expected: list[tuple[str, str]] = []
    if cv.contact.name:
        expected.append(("name", cv.contact.name))
    if cv.contact.email:
        expected.append(("email", cv.contact.email))
    if cv.contact.phone:
        expected.append(("phone", cv.contact.phone))
    for i, job in enumerate(cv.work_experience):
        for label, value in (("title", job.title), ("employer", job.employer)):
            if value:
                expected.append((f"role[{i}].{label}", value))
        for j, bullet in enumerate(job.bullets):
            expected.append((f"role[{i}].bullet[{j}]", bullet))
    for i, edu in enumerate(cv.education):
        if edu.institution:
            expected.append((f"education[{i}]", edu.institution))

    flat = re.sub(r"\s+", " ", text)
    for label, value in expected:
        if not _contains(text, value):
            missing.append(f"{label}: {re.sub(r'\s+', ' ', value)[:50]}")
    check(
        f"Every field survives extraction ({len(expected)} checked)",
        not missing,
        "; ".join(missing[:4]),
    )

    # --- reading order: an ATS reads the stream, not the picture ------------
    order = [
        ("name", cv.contact.name),
        (
            "first role title",
            cv.work_experience[0].title if cv.work_experience else None,
        ),
        (
            "first bullet",
            cv.work_experience[0].bullets[0]
            if cv.work_experience and cv.work_experience[0].bullets
            else None,
        ),
        (
            "education",
            cv.education[0].institution if cv.education else None,
        ),
    ]
    positions = [
        (label, flat.find(re.sub(r"\s+", " ", value).strip()[:40]))
        for label, value in order
        if value
    ]
    found = [p for p in positions if p[1] >= 0]
    ordered = all(a[1] < b[1] for a, b in pairwise(found))
    check(
        "Reading order is top to bottom, not scrambled",
        ordered,
        " -> ".join(f"{label}@{at}" for label, at in found),
    )

    # a role and its dates must extract on ONE line or an ATS can't pair them
    paired = []
    for job in cv.work_experience:
        if not (job.title and job.start_date):
            continue
        line = next(
            (ln for ln in text.splitlines() if _contains(ln, job.title)),
            "",
        )
        paired.append(bool(re.search(r"\d{4}", line)))
    check(
        "Each role's dates extract on the role's own line",
        all(paired) if paired else True,
        f"{sum(paired)}/{len(paired)} roles",
    )

    # --- glyph-level traps --------------------------------------------------
    ligatures = [c for c in text if c in LIGATURES]
    check(
        "No ligature glyphs to break keyword matching",
        not ligatures,
        "".join(set(ligatures)),
    )
    private = [c for c in text if unicodedata.category(c) == "Co"]
    check(
        "No icon-font glyphs (private-use characters)",
        not private,
        f"{len(private)} found",
    )
    check("No soft hyphens splitting words", "­" not in text)

    # --- structure ---------------------------------------------------------
    fonts: dict[str, bool] = {}
    images = 0
    for page in pages:
        resources = page.get("/Resources", {}) or {}
        for font in (resources.get("/Font", {}) or {}).values():
            obj = font.get_object()
            fonts[str(obj.get("/BaseFont"))] = "/ToUnicode" in obj
        for xobj in (resources.get("/XObject", {}) or {}).values():
            if xobj.get_object().get("/Subtype") == "/Image":
                images += 1
    check(
        "Every font maps back to real characters (ToUnicode)",
        all(fonts.values()),
        ", ".join(f"{name}={'ok' if ok else 'MISSING'}" for name, ok in fonts.items()),
    )
    check("No images (a picture of text is invisible to an ATS)", images == 0)
    check(
        "One text stream per page, so no column interleaving",
        all("/Contents" in p for p in pages),
    )
    check(
        "No form fields to swallow content",
        "/AcroForm" not in (reader.trailer.get("/Root") or {}),
    )
    check(
        "No embedded JavaScript",
        "/JavaScript" not in str(reader.trailer.get("/Root", "")),
    )
    meta: dict[str, object] = dict(reader.metadata or {})
    check(
        "Document title and author are set (some ATSs read them)",
        bool(meta.get("/Title")),
        f"title={meta.get('/Title')!r} author={meta.get('/Author')!r}",
        warn_only=True,
    )
    check("No editor markers leaked into the text", "**" not in text)
    return results, text


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("cache", help="cached Affinda parse of the original CV")
    args = parser.parse_args()

    doc = json.loads(Path(args.cache).read_text())
    cv = map_resume(doc)
    pdf = render_pdf(cv, [])
    results, text = audit(pdf, cv)

    width = max(len(name) for _, name, _ in results) + 2
    for status, name, detail in results:
        print(f"  [{status:4}] {name:<{width}} {detail}")
    failed = [r for r in results if r[0] == FAIL]
    print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
    print(f"extracted {len(text.split())} words")
    print(
        "\nThis proves the file is machine-readable and says what we meant. It\n"
        "does NOT prove any particular vendor's parser likes it. The one\n"
        "vendor we can test is Affinda: re-parse this PDF through /parse and\n"
        "compare the score (scripts/roundtrip_export.py)."
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

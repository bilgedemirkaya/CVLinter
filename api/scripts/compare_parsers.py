"""Side by side: Affinda versus our own reader (ROADMAP 6m).

    uv run python scripts/compare_parsers.py            # cached corpus
    uv run python scripts/compare_parsers.py FILE...    # original CV files

Cached corpus: each cached Affinda parse is rendered to a PDF with our own
export, then read back by our parser, and the fields are compared. That
tests field sorting on clean single-column files only; messy layouts need
original files. With FILE arguments, each file goes through both parsers
(one Affinda credit each, unless cached).

Prints counts and field names, never CV content.
"""

import asyncio
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")

from app.models import ParseResponse  # noqa: E402
from app.services.export_pdf import render_pdf  # noqa: E402
from app.services.mapper import map_resume  # noqa: E402
from app.services.own_parser import OwnParser  # noqa: E402
from app.services.report import deterministic_findings  # noqa: E402
from scripts.report_signals import iter_corpus  # noqa: E402


def _same(a: str | None, b: str | None) -> bool:
    return " ".join((a or "").lower().split()) == " ".join((b or "").lower().split())


def _digits(value: str | None) -> str:
    return "".join(c for c in value or "" if c.isdigit())


def _month(value: str | None) -> str | None:
    return value[:7] if value and value != "Present" else value


def compare(theirs: ParseResponse, ours: ParseResponse) -> dict[str, Any]:
    """Field by field: True where both parsers agree."""
    checks: dict[str, Any] = {
        "name": _same(theirs.contact.name, ours.contact.name),
        "email": _same(theirs.contact.email, ours.contact.email),
        "phone": _digits(theirs.contact.phone) == _digits(ours.contact.phone),
        "jobs": (len(theirs.work_experience), len(ours.work_experience)),
        "education": (len(theirs.education), len(ours.education)),
        "projects": (len(theirs.projects), len(ours.projects)),
        "country": theirs.pay_inputs.country_code == ours.pay_inputs.country_code,
    }
    pairs = list(zip(theirs.work_experience, ours.work_experience, strict=False))
    checks["titles"] = sum(_same(a.title, b.title) for a, b in pairs), len(pairs)
    checks["employers"] = (
        sum(_same(a.employer, b.employer) for a, b in pairs),
        len(pairs),
    )
    checks["dates"] = (
        sum(
            _month(a.start_date) == _month(b.start_date)
            and _month(a.end_date) == _month(b.end_date)
            for a, b in pairs
        ),
        len(pairs),
    )
    checks["bullets"] = (
        sum(len(b.bullets) for b in ours.work_experience),
        sum(len(a.bullets) for a in theirs.work_experience),
    )
    years = theirs.pay_inputs.years_experience, ours.pay_inputs.years_experience
    checks["years"] = years
    return checks


async def main() -> None:
    os.environ.setdefault("DISK_CACHE", "1")
    parser = OwnParser()
    totals: dict[str, list[int]] = {}
    files = [Path(p) for p in sys.argv[1:]]
    cases: list[tuple[str, dict[str, Any], Path | None]]
    if files:
        from app.services.affinda_parser import get_parser

        cases = [
            (f.name, await get_parser().parse_cv(f.read_bytes(), f.name), f)
            for f in files
        ]
    else:
        cases = [(label, doc, None) for label, doc in iter_corpus()]

    for label, affinda_doc, path in cases:
        theirs = map_resume(affinda_doc)
        if path is None:
            content, name = render_pdf(theirs, []), "cv.pdf"
        else:
            content, name = path.read_bytes(), path.name
        ours_doc = await parser.parse_cv(content, name)
        ours = map_resume(ours_doc)
        checks = compare(theirs, ours)
        rules_theirs = sorted(
            {f.rule for f in deterministic_findings(affinda_doc, theirs)}
        )
        rules_ours = sorted({f.rule for f in deterministic_findings(ours_doc, ours)})
        print(f"\n{label[:40]}")
        for field, value in checks.items():
            print(f"  {field:10} {value}")
            if isinstance(value, bool):
                totals.setdefault(field, [0, 0])
                totals[field][0] += value
                totals[field][1] += 1
        only_theirs = set(rules_theirs) - set(rules_ours)
        only_ours = set(rules_ours) - set(rules_theirs)
        print(f"  rules only Affinda: {sorted(only_theirs)}")
        print(f"  rules only ours:    {sorted(only_ours)}")

    print("\nAgreement")
    for field, (agree, total) in totals.items():
        print(f"  {field:10} {agree}/{total}")


if __name__ == "__main__":
    asyncio.run(main())

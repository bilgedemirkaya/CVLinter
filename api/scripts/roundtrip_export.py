"""Round-trip an export through the real parser: the strongest evidence we
can get that the exported PDF is machine-readable.

Export the CV, send the PDF back through Affinda, and compare what comes out
against what went in. A clean round trip means a production-grade CV parser
reads our template correctly. It does not mean every ATS will, since each
vendor runs its own parser (see the caveats printed at the end).

SPENDS ONE AFFINDA CREDIT per run. Requires AFFINDA_API_KEY.

    uv run python scripts/roundtrip_export.py .cache/<hash>.json

Needs: an Affinda key and the local corpus. Spends one Affinda credit per run.
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.checks.parse_signals import detect_signals
from app.checks.score import compute_score
from app.export.pdf import render_pdf
from app.models import ParseResponse
from app.parsing import affinda
from app.parsing.mapper import map_resume


def field_rows(cv: ParseResponse) -> list[tuple[str, str]]:
    rows = [
        ("name", cv.contact.name or ""),
        ("email", cv.contact.email or ""),
        ("phone", cv.contact.phone or ""),
        ("location", cv.contact.location or ""),
        ("roles", str(len(cv.work_experience))),
        ("bullets", str(sum(len(j.bullets) for j in cv.work_experience))),
        ("education entries", str(len(cv.education))),
        ("skills listed", str(len(cv.skills_flat))),
    ]
    for i, job in enumerate(cv.work_experience):
        rows.append((f"role {i + 1}", f"{job.title} / {job.employer}"))
        rows.append((f"role {i + 1} dates", f"{job.start_date} - {job.end_date}"))
    return rows


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("cache", help="cached Affinda parse of the ORIGINAL CV")
    args = parser.parse_args()

    original_doc = json.loads(Path(args.cache).read_text())
    before = map_resume(original_doc)
    before.findings = detect_signals(original_doc, before)
    before.score = compute_score(before)

    pdf = render_pdf(before, [])
    print(f"exported {len(pdf)} bytes; sending it back through Affinda...")

    reparsed_doc = await affinda.parse_cv(pdf, "cvlinter-export.pdf")
    after = map_resume(reparsed_doc)
    after.findings = detect_signals(reparsed_doc, after)
    after.score = compute_score(after)

    # keyed, not zipped: a round trip that drops a role changes the row count,
    # and pairing by position would hide exactly that
    was_by_label = dict(field_rows(before))
    now_by_label = dict(field_rows(after))
    labels = list(was_by_label) + [k for k in now_by_label if k not in was_by_label]

    print(f"\n{'field':22}{'original':<38}{'after round trip':<38}")
    same = 0
    for label in labels:
        was = was_by_label.get(label, "(absent)")
        now = now_by_label.get(label, "(absent)")
        if was == now:
            same += 1
        print(f"{' ' if was == now else '*'}{label:21}{was[:36]:<38}{now[:36]:<38}")

    print(f"\n{same}/{len(labels)} fields identical after the round trip")
    print(f"parse score: {before.score.overall} -> {after.score.overall}")
    print(
        f"parse-lane findings: "
        f"{sum(1 for f in before.findings if f.lane == 'parse')} -> "
        f"{sum(1 for f in after.findings if f.lane == 'parse')}"
    )
    print(
        "\nWhat this does and does not show: a clean round trip means one\n"
        "production CV parser reads our template correctly. Workday,\n"
        "Greenhouse, Taleo and the rest each run their own parser, and none of\n"
        "them is testable from here."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))

"""Build the landing page's sample report.

A fictional engineer's CV, shaped like an Affinda response and run through
the REAL pipeline (deterministic rules only; no network, no credits). The
output is committed at web/src/data/sample-report.json so the landing page
can show a full report in one click. The person is invented; the analysis
is not.

Rerun after detector or scoring changes:

    uv run python scripts/build_sample_report.py

Needs: nothing. ./check.sh runs it and fails if the output is stale.
"""

import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.checks.report import deterministic_findings
from app.checks.score import compute_score
from app.parsing.mapper import map_resume

OUT_PATH = (
    Path(__file__).resolve().parent.parent.parent
    / "web"
    / "src"
    / "data"
    / "sample-report.json"
)

# The fictional CV, shaped like an Affinda response. The tests read the
# same file, so the sample report and the test suite agree.
SAMPLE_DOC_PATH = (
    Path(__file__).resolve().parent.parent / "tests" / "data" / "sample_affinda.json"
)


def main() -> None:
    doc: dict[str, Any] = json.loads(SAMPLE_DOC_PATH.read_text())
    parsed = map_resume(doc)
    parsed.findings = deterministic_findings(doc, parsed)
    parsed.score = compute_score(parsed)
    # Slim the raw payload for the web bundle: the preview needs the raw
    # text (skills section slice) and the page count (fit target).
    parsed.raw = {
        "data": {"rawText": doc["data"]["rawText"]},
        "meta": {"pages": [{"pageIndex": 0}]},
    }

    OUT_PATH.parent.mkdir(exist_ok=True)
    OUT_PATH.write_text(parsed.model_dump_json(indent=2) + "\n")

    score = parsed.score
    print(f"wrote {OUT_PATH}")
    print(f"score: {score.overall if score else '-'}")
    for finding in parsed.findings:
        print(
            f"  [{finding.severity}] {finding.rule or 'parse'}: {finding.message[:80]}"
        )


if __name__ == "__main__":
    main()

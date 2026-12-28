"""Print parse signals for the corpus — the detection-tuning loop.

Covers every CV parsed through the local app (.cache/, automatic) plus the
curated fixtures in fixtures/. Usage, from api/:

    uv run python scripts/report_signals.py            # everything
    uv run python scripts/report_signals.py jordan      # names containing "jordan"

Needs: the local corpus (.cache/ and fixtures/), which only exists on a machine that has parsed CVs.
"""

import json
import sys
from collections.abc import Iterator
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))

from app.parsing.mapper import map_resume

API_DIR = Path(__file__).parents[1]


def iter_corpus() -> Iterator[tuple[str, dict]]:
    """Yield (label, doc), fixtures first, then cached parses not already seen."""
    seen_ids = set()
    for path in sorted((API_DIR / "fixtures").glob("*_parse.json")):
        doc = json.loads(path.read_text())
        seen_ids.add((doc.get("meta") or {}).get("identifier"))
        yield path.name, doc
    for path in sorted((API_DIR / ".cache").glob("*.json")):
        doc = json.loads(path.read_text())
        meta = doc.get("meta") or {}
        if meta.get("identifier") in seen_ids:
            continue
        yield f"{meta.get('fileName') or path.stem[:8]} (cache)", doc


def report(label: str, doc: dict) -> None:
    from app.checks.report import deterministic_findings

    parsed = map_resume(doc)
    findings = deterministic_findings(doc, parsed)
    counts = {
        s: sum(1 for x in findings if x.severity == s)
        for s in ("error", "warning", "info")
    }
    lint = sum(1 for x in findings if x.lane == "content")
    print(
        f"\n{label} — {counts['error']} error, {counts['warning']} warning, "
        f"{counts['info']} info ({lint} content lint)"
    )
    for s in findings:
        lane = "lint" if s.lane == "content" else "parse"
        print(f"  [{lane}|{s.severity:7}] {s.field_path}: {s.message}")


if __name__ == "__main__":
    needle = sys.argv[1].lower() if len(sys.argv) > 1 else ""
    matched = False
    for label, doc in iter_corpus():
        if needle in label.lower():
            report(label, doc)
            matched = True
    if not matched:
        sys.exit(f"nothing in the corpus matches {needle!r}")

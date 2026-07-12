"""Print parse signals for the corpus — the detection-tuning loop.

Covers every CV parsed through the local app (.cache/, automatic) plus the
curated fixtures in fixtures/. Usage, from api/:

    uv run python scripts/report_signals.py            # everything
    uv run python scripts/report_signals.py jordan      # names containing "jordan"
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))

from app.services.mapper import map_resume  # noqa: E402
from app.services.parse_signals import detect_signals  # noqa: E402

API_DIR = Path(__file__).parents[1]


def iter_corpus():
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
    signals = detect_signals(doc, map_resume(doc))
    counts = {
        s: sum(1 for x in signals if x.severity == s)
        for s in ("error", "warning", "info")
    }
    print(
        f"\n{label} — {counts['error']} error, "
        f"{counts['warning']} warning, {counts['info']} info"
    )
    for s in signals:
        print(f"  [{s.severity:7}] {s.field_path}: {s.message}")


if __name__ == "__main__":
    needle = sys.argv[1].lower() if len(sys.argv) > 1 else ""
    matched = False
    for label, doc in iter_corpus():
        if needle in label.lower():
            report(label, doc)
            matched = True
    if not matched:
        sys.exit(f"nothing in the corpus matches {needle!r}")

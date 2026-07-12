"""Print the parse signals for a saved fixture — the detection-tuning loop.

    uv run python scripts/report_signals.py                # all fixtures
    uv run python scripts/report_signals.py baris          # one fixture
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))

from app.services.mapper import map_resume  # noqa: E402
from app.services.parse_signals import detect_signals  # noqa: E402

FIXTURES = Path(__file__).parents[1] / "fixtures"


def report(path: Path) -> None:
    doc = json.loads(path.read_text())
    signals = detect_signals(doc, map_resume(doc))
    counts = {s: sum(1 for x in signals if x.severity == s) for s in ("error", "warning", "info")}
    print(f"\n{path.name} — {counts['error']} error, {counts['warning']} warning, {counts['info']} info")
    for s in signals:
        print(f"  [{s.severity:7}] {s.field_path}: {s.message}")


if __name__ == "__main__":
    pattern = f"{sys.argv[1]}*_parse.json" if len(sys.argv) > 1 else "*_parse.json"
    paths = sorted(FIXTURES.glob(pattern))
    if not paths:
        sys.exit(f"no fixtures match {pattern}")
    for path in paths:
        report(path)

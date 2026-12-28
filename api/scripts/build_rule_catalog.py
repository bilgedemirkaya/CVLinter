"""Ship the rule catalog to the web app.

The public rule list on /guide is generated from app/rules.py so the page
can never claim a check the code doesn't run, or describe it differently.
Rerun after editing the catalog:

    uv run python scripts/build_rule_catalog.py

Needs: nothing. ./check.sh runs it and fails if the output is stale.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.rules import CATALOG

OUT_PATH = (
    Path(__file__).resolve().parent.parent.parent
    / "web"
    / "src"
    / "data"
    / "rules.json"
)


def main() -> None:
    rules = sorted(CATALOG.values(), key=lambda r: (r.priority, r.id))
    OUT_PATH.parent.mkdir(exist_ok=True)
    OUT_PATH.write_text(json.dumps([r.model_dump() for r in rules], indent=2) + "\n")
    print(f"wrote {OUT_PATH} ({len(rules)} rules)")
    for rule in rules:
        print(f"  {rule.priority:>3} {rule.lane:<8} {rule.id}")


if __name__ == "__main__":
    main()

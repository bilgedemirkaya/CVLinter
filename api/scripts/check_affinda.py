"""Check the Affinda setup end to end and say which part is broken.

    uv run python scripts/check_affinda.py            # free checks only
    uv run python scripts/check_affinda.py --create   # also try one parse

Reads the repo-root .env the same way the API does. Everything except
--create is a read: no document is created and no credit is spent. --create
sends a tiny synthetic PDF (no personal data). If Affinda refuses it, nothing
is charged; if it works, it uses one document.

Written after 2026-12-22, when parsing failed with 403 everywhere and the
error blamed mismatched IDs. The IDs were fine; the trial had ended. These
checks tell those apart in one run.

Prod reads the same three values from Fly secrets. If this passes locally and
prod still fails, prod's secrets differ from your .env.

Needs: an Affinda key (AFFINDA_API_KEY, AFFINDA_WORKSPACE_ID).
"""

import argparse
import asyncio
import datetime
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from affinda import AffindaAPI, TokenCredential
from dotenv import load_dotenv

ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"
NAMES = ("AFFINDA_API_KEY", "AFFINDA_WORKSPACE_ID", "AFFINDA_DOC_TYPE_ID")


def ok(label: str, passed: bool, detail: str = "") -> bool:
    print(
        f"  [{'PASS' if passed else 'FAIL'}] {label}"
        + (f"  {detail}" if detail else "")
    )
    return passed


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--create", action="store_true", help="try one real parse")
    args = parser.parse_args()
    load_dotenv(ROOT_ENV)

    print("Values")
    values = {name: os.environ.get(name, "") for name in NAMES}
    for name, value in values.items():
        if not ok(f"{name} is set", bool(value)):
            return 1
        # dotenv drops an unquoted "# comment"; a Fly secret keeps it verbatim
        clean = not any(c in value for c in " \t#")
        ok(
            f"{name} has no spaces or '#'",
            clean,
            "" if clean else "a pasted comment is sent to Affinda as part of the value",
        )

    client = AffindaAPI(
        credential=TokenCredential(token=values["AFFINDA_API_KEY"]),
        base_url=os.environ.get("AFFINDA_BASE_URL", "https://api.affinda.com"),
    )

    print("Account (free reads)")
    try:
        orgs = list(client.get_all_organizations())
    except Exception as exc:  # the one place a broad catch is the point
        ok("the key is accepted", False, f"{type(exc).__name__}: {exc}"[:160])
        print("  The key itself is wrong, or AFFINDA_BASE_URL is the wrong region.")
        return 1
    ok("the key is accepted", True, f"{len(orgs)} organization(s)")

    workspace, doc_type = values["AFFINDA_WORKSPACE_ID"], values["AFFINDA_DOC_TYPE_ID"]
    home = None
    for org in orgs:
        if not org.identifier:
            continue
        workspaces = [
            w.identifier for w in client.get_all_workspaces(organization=org.identifier)
        ]
        if workspace in workspaces:
            home = org
    if home is None or not home.identifier:
        ok("the workspace belongs to one of the key's organizations", False)
        return 1
    ok("the workspace belongs to one of the key's organizations", True)
    doc_types = [
        d.identifier for d in client.get_document_types(organization=home.identifier)
    ]
    if not ok(
        "the document type belongs to the same organization", doc_type in doc_types
    ):
        print(f"  Document types there: {', '.join(doc_types)}")
        return 1
    if getattr(home, "is_trial", False):
        print(
            "  [NOTE] this organization is on a trial; when it ends, parsing returns 403"
        )

    today = datetime.date.today()
    start = (today.replace(day=1) - datetime.timedelta(days=150)).strftime("%Y-%m")
    usage = client.get_usage_by_workspace(
        workspace, start=start, end=today.strftime("%Y-%m")
    )
    used = ", ".join(f"{u.month}: {u.count}" for u in usage) or "none"
    print(f"  documents created in the last months: {used}")

    if not args.create:
        print("\nConfig is consistent. Run with --create to test an actual parse.")
        return 0

    print("Creating one document (synthetic PDF)")
    os.environ["DISK_CACHE"] = ""  # don't cache a probe
    from weasyprint import HTML

    from app.parsing import affinda

    stamp = datetime.datetime.now().isoformat()
    pdf = HTML(
        string=f"<h1>Setup Check</h1><p>check@example.com</p><h2>EXPERIENCE</h2>"
        f"<p>Engineer, Acme 2020 to 2024 ({stamp})</p>"
    ).write_pdf()
    try:
        asyncio.run(affinda.parse_cv(pdf, "setup-check.pdf"))
    except Exception:
        ok("Affinda will create documents", False)
        print(
            "  Config is consistent but creation is refused: the account can't "
            "create documents. Check the plan in the Affinda dashboard."
        )
        return 1
    ok("Affinda will create documents", True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

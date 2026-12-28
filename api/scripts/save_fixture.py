"""Save a parsed CV as a local fixture for detection tuning.

Every CV parsed through the local app is already captured in .cache/ (keyed
by file hash), so promoting one needs no Affinda call. Usage, from api/:

    uv run python scripts/save_fixture.py                  # list cache + workspace
    uv run python scripts/save_fixture.py 0392d006 jordan  # -> fixtures/jordan_parse.json

The reference can be a cache hash prefix or an Affinda document identifier —
the script checks the local cache first, then the workspace (retrieval is
free, no credit).

Fixtures contain the CV owner's personal data — collect them with consent.

Needs: the local corpus; listing the Affinda workspace also needs an Affinda key.
"""

import json
import os
import sys
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).parents[2] / ".env")

BASE_URL = os.environ["AFFINDA_BASE_URL"]
HEADERS = {"Authorization": "Bearer " + os.environ["AFFINDA_API_KEY"]}
FIXTURES = Path(__file__).parents[1] / "fixtures"
CACHE = Path(__file__).parents[1] / ".cache"


def list_documents() -> None:
    response = httpx.get(
        f"{BASE_URL}/v3/documents",
        params={"workspace": os.environ["AFFINDA_WORKSPACE_ID"]},
        headers=HEADERS,
    )
    response.raise_for_status()
    body = response.json()
    documents = body.get("results", body if isinstance(body, list) else [])
    for doc in documents:
        meta = doc.get("meta", doc)
        status = "failed" if meta.get("failed") else "ok"
        print(f"{meta.get('identifier')}  {status:6}  {meta.get('fileName')}")


def list_cache() -> None:
    for path in sorted(CACHE.glob("*.json")):
        doc = json.loads(path.read_text())
        meta = doc.get("meta") or {}
        print(f"{path.stem[:8]}  {meta.get('fileName')}")


def save(reference: str, name: str) -> None:
    """Resolve a cache hash prefix or Affinda identifier and save a fixture."""
    target = FIXTURES / f"{name}_parse.json"

    matches = [p for p in CACHE.glob("*.json") if p.stem.startswith(reference)]
    if len(matches) > 1:
        sys.exit(
            f"{len(matches)} cache entries match {reference!r} — use more characters"
        )
    if matches:
        target.write_text(matches[0].read_text())
        print(f"saved {target} (from local cache)")
        return

    response = httpx.get(f"{BASE_URL}/v3/documents/{reference}", headers=HEADERS)
    if response.status_code == 404:
        sys.exit(
            f"{reference!r} matches nothing in .cache/ and no Affinda document.\n"
            "Run with no arguments to list both."
        )
    response.raise_for_status()
    target.write_text(json.dumps(response.json(), indent=2))
    print(f"saved {target} (from Affinda workspace)")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "cache"]  # old subcommand, tolerated
    if len(args) == 0:
        print("-- local cache --")
        list_cache()
        print("-- Affinda workspace --")
        list_documents()
    elif len(args) == 2:
        save(args[0], args[1])
    else:
        sys.exit(__doc__)

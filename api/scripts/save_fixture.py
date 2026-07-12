"""Save a parsed CV as a local fixture for detection tuning.

Every CV parsed through the local app is already captured in .cache/ (keyed
by file hash), so no extra Affinda call is needed. Usage, from api/:

    uv run python scripts/save_fixture.py cache            # list local parses
    uv run python scripts/save_fixture.py cache 3f2a baris # promote to fixtures/

Or from the Affinda workspace (retrieval is free, no credit):

    uv run python scripts/save_fixture.py                  # list recent documents
    uv run python scripts/save_fixture.py gnmzhtgt baris   # -> fixtures/baris_parse.json

Fixtures contain the CV owner's personal data — collect them with consent.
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


def save(identifier: str, name: str) -> None:
    response = httpx.get(f"{BASE_URL}/v3/documents/{identifier}", headers=HEADERS)
    response.raise_for_status()
    path = FIXTURES / f"{name}_parse.json"
    path.write_text(json.dumps(response.json(), indent=2))
    print(f"saved {path.relative_to(Path.cwd())}")


def list_cache() -> None:
    for path in sorted(CACHE.glob("*.json")):
        doc = json.loads(path.read_text())
        meta = doc.get("meta") or {}
        print(f"{path.stem[:8]}  {meta.get('fileName')}")


def promote_from_cache(hash_prefix: str, name: str) -> None:
    matches = [p for p in CACHE.glob("*.json") if p.stem.startswith(hash_prefix)]
    if len(matches) != 1:
        sys.exit(f"{len(matches)} cache entries match {hash_prefix!r} — need exactly 1")
    target = FIXTURES / f"{name}_parse.json"
    target.write_text(matches[0].read_text())
    print(f"saved {target}")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["cache"]:
        if len(args) == 1:
            list_cache()
        elif len(args) == 3:
            promote_from_cache(args[1], args[2])
        else:
            sys.exit(__doc__)
    elif len(args) == 0:
        list_documents()
    elif len(args) == 2:
        save(args[0], args[1])
    else:
        sys.exit(__doc__)

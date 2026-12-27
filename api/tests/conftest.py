"""Shared test setup.

Tests must never reach the live Affinda or Anthropic API (a test once did,
silently; the parse fallback would reach Anthropic when Affinda fails).
Importing `main` autoloads the repo-root .env, but load_dotenv never
overrides variables that already exist — so the credentials are pinned to
empty BEFORE the import, and no import ordering is load-bearing.
"""

import json
import os
from pathlib import Path

import pytest

os.environ["PARSE_RATE_LIMIT_PER_HOUR"] = "10000"  # read at import time
os.environ["DISK_CACHE"] = "true"  # cache tests point it at tmp_path
for _var in ("AFFINDA_API_KEY", "AFFINDA_WORKSPACE_ID", "ANTHROPIC_API_KEY"):
    os.environ[_var] = ""

from fastapi.testclient import TestClient  # noqa: E402

from main import app  # noqa: E402

FIXTURES = Path(__file__).parents[1] / "fixtures"


@pytest.fixture(autouse=True)
def fresh_caches():
    """Each test starts with empty in-memory caches, rate limits, Affinda
    daily count and AI spend, so one test's usage can't answer or block another's."""
    from app import cache, spend
    from app.parsing import affinda
    from app.routes import limits

    cache._memory.clear()
    limits._times.clear()
    affinda._calls_today = (affinda._today(), 0)
    spend._spent = (spend._today(), 0.0)


@pytest.fixture(scope="session")
def client() -> TestClient:
    return TestClient(app)


def _load_fixture(name: str) -> dict:
    """Corpus fixtures hold real people's data and may be deleted before a
    push — tests that rely on one skip rather than fail when it's absent."""
    path = FIXTURES / name
    if not path.exists():
        pytest.skip(f"corpus fixture {name} not present on this machine")
    with open(path) as f:
        return json.load(f)


@pytest.fixture(scope="session")
def sample_doc() -> dict:
    """A real (saved) Affinda parse of a real CV."""
    return _load_fixture("sample_parse.json")


@pytest.fixture(scope="session")
def baris_doc() -> dict:
    """Corpus CV #2: no dedicated skills section, all skills prose-derived."""
    return _load_fixture("baris_parse.json")

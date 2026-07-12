"""Shared test setup.

Importing `main` autoloads the repo-root .env (real Affinda credentials), so
credentials are stripped AFTER the import — no test can ever reach the live
Affinda API. A test once did, silently; this ordering is load-bearing.
"""

import json
import os
from pathlib import Path

import pytest

os.environ["PARSE_RATE_LIMIT_PER_HOUR"] = "10000"  # read at main import time

from fastapi.testclient import TestClient  # noqa: E402

import app.services.affinda_parser as affinda_parser  # noqa: E402
from main import app  # noqa: E402

for _var in ("AFFINDA_API_KEY", "AFFINDA_WORKSPACE_ID"):
    os.environ.pop(_var, None)
affinda_parser._parser = None

FIXTURES = Path(__file__).parents[1] / "fixtures"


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

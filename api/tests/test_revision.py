"""Fix flow (Phase 4a): suggestions compose only from the user's material —
the fact guard rejects invented numbers in code, not in the prompt."""

import asyncio

import pytest

import app.services.revision as revision
from app.services.revision import (
    Revision,
    RevisionError,
    check_fact_guard,
    revise_bullet,
)

BULLET = "Worked on improving the dashboard performance for enterprise users"


def _run(rule="weak-opener", bullet=BULLET, answers=None, role="Acme"):
    return asyncio.run(revise_bullet(rule, bullet, answers or [], role))


@pytest.fixture
def enabled(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")


def test_fact_guard_allows_numbers_from_the_user():
    assert (
        check_fact_guard("Cut latency 40% for 10,000 users", "40% faster\n10000 users")
        is None
    )


def test_fact_guard_catches_invented_numbers():
    assert check_fact_guard("Improved performance by 60%", BULLET) == "60"


def test_fact_guard_is_separator_insensitive():
    # "10,000" in the suggestion matches "10000" in the user's answer
    assert check_fact_guard("served 10,000 users", "about 10000 users") is None


def test_happy_path_returns_revision(enabled, monkeypatch):
    monkeypatch.setattr(
        revision,
        "_generate",
        lambda rule, b, a, r: Revision(
            revised="Cut dashboard load time 40% for enterprise users"
        ),
    )
    out = _run(answers=["cut load time by 40%"])
    assert out == "Cut dashboard load time 40% for enterprise users"


def test_invented_number_is_rejected(enabled, monkeypatch):
    """The structural guard: the model said 60%, the user never did."""
    monkeypatch.setattr(
        revision,
        "_generate",
        lambda rule, b, a, r: Revision(revised="Improved performance by 60%"),
    )
    with pytest.raises(RevisionError, match="invented a number"):
        _run(answers=["it got faster"])


def test_disabled_without_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(RevisionError):
        _run()


def test_failure_raises_revision_error(enabled, monkeypatch):
    def boom(rule, b, a, r):
        raise RuntimeError("api unreachable")

    monkeypatch.setattr(revision, "_generate", boom)
    with pytest.raises(RevisionError):
        _run()


# --- endpoint ---------------------------------------------------------------


def test_endpoint_happy_path(client, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(
        revision,
        "_generate",
        lambda rule, b, a, r: Revision(revised="Led the dashboard rebuild"),
    )
    r = client.post(
        "/revise",
        json={"rule": "weak-opener", "bullet": BULLET, "answers": ["led the rebuild"]},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["revised"] == "Led the dashboard rebuild"
    assert body["method_version"] == "fix-flow/v2"


def test_endpoint_rejects_non_bullet(client, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    r = client.post("/revise", json={"rule": "weak-opener", "bullet": "hi"})
    assert r.status_code == 400


def test_endpoint_rejects_oversized_answers(client, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    r = client.post(
        "/revise",
        json={"rule": "weak-opener", "bullet": BULLET, "answers": ["x" * 501]},
    )
    assert r.status_code == 400


def test_endpoint_503_when_unconfigured(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    r = client.post("/revise", json={"rule": "weak-opener", "bullet": BULLET})
    assert r.status_code == 503


def test_endpoint_502_when_guard_rejects(client, monkeypatch, caplog):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(
        revision,
        "_generate",
        lambda rule, b, a, r: Revision(revised="Grew revenue 300%"),
    )
    r = client.post("/revise", json={"rule": "vague-claim", "bullet": BULLET})
    assert r.status_code == 502
    assert "invented a number" in r.json()["detail"]
    # telemetry logs the rule and outcome only — never bullet text
    assert BULLET not in caplog.text

"""Contact form delivery: validated, rate-limited, and never logged."""

import logging

import pytest


@pytest.fixture(autouse=True)
def fresh_rate_limit():
    """The spam ceiling is deliberately low (5/hour per IP), so tests must
    not inherit each other's usage of it."""
    import main

    main._feedback_times.clear()


@pytest.fixture
def configured(monkeypatch):
    """A configured server whose transport is captured, not called."""
    monkeypatch.setenv("RESEND_API_KEY", "test-key")
    sent = {}

    async def fake_send(name, email, message):
        sent.update(name=name, email=email, message=message)

    monkeypatch.setattr("main.send_feedback", fake_send)
    return sent


def _body(**over):
    return {
        "name": "Jordan Reyes",
        "email": "jordan@example.com",
        "message": "The skills check flagged a line that reads fine to me.",
        **over,
    }


def test_message_is_relayed(client, configured):
    r = client.post("/feedback", json=_body())
    assert r.status_code == 200
    assert r.json() == {"sent": True}
    assert configured["email"] == "jordan@example.com"
    assert "flagged a line" in configured["message"]


def test_unconfigured_server_says_so(client, monkeypatch):
    monkeypatch.delenv("RESEND_API_KEY", raising=False)
    r = client.post("/feedback", json=_body())
    assert r.status_code == 503
    assert "directly" in r.json()["detail"]


@pytest.mark.parametrize(
    "over",
    [
        {"name": ""},
        {"email": "not-an-email"},
        {"email": "spaced @example.com"},
        {"message": "too short"},
    ],
)
def test_bad_input_is_rejected(client, configured, over):
    assert client.post("/feedback", json=_body(**over)).status_code == 400


def test_oversized_message_is_rejected(client, configured):
    r = client.post("/feedback", json=_body(message="x" * 5000))
    assert r.status_code == 413


def test_honeypot_drops_silently(client, configured):
    """A bot filled the hidden field: report success, send nothing."""
    r = client.post("/feedback", json=_body(trap="http://spam.example"))
    assert r.status_code == 200
    assert configured == {}


def test_message_never_reaches_the_logs(client, configured, caplog):
    secret = "my private employer name and salary expectations"
    with caplog.at_level(logging.INFO):
        client.post("/feedback", json=_body(message=secret))
    assert secret not in caplog.text
    assert "feedback_sent" in caplog.text

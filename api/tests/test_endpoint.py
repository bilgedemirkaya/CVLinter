"""/parse endpoint validation, rate limiting, and the parse-service cache."""

import asyncio
import logging

import pytest

from app.parsing import affinda
from app.parsing import read as read_cv_module
from app.parsing.errors import PARSER_UNAVAILABLE, ReadError, unavailable
from app.routes import limits
from app.routes.parse import MAX_FILE_SIZE


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_rejects_unsupported_extension(client):
    r = client.post("/parse", files={"file": ("cv.txt", b"hello", "text/plain")})
    assert r.status_code == 415


def test_rejects_empty_file(client):
    r = client.post("/parse", files={"file": ("cv.pdf", b"", "application/pdf")})
    assert r.status_code == 400


def test_rejects_oversized_file(client):
    # past the file limit and the multipart wrapping the route allows for
    big = b"x" * (MAX_FILE_SIZE + 128 * 1024)
    r = client.post("/parse", files={"file": ("cv.pdf", big, "application/pdf")})
    assert r.status_code == 413


def test_missing_credentials_is_a_plain_503_with_the_detail_in_the_log(client, caplog):
    """Visitors used to see our setting names ("AFFINDA_API_KEY", "workspace
    belongs to a different organization") and could do nothing with them; on
    2026-12-22 that text also guessed the cause wrong. The visitor gets one
    plain sentence; the operator gets the specifics in the server log."""
    with caplog.at_level(logging.ERROR):
        r = client.post(
            "/parse", files={"file": ("cv.pdf", b"%PDF-1.4", "application/pdf")}
        )
    assert r.status_code == 503
    detail = r.json()["detail"]
    assert detail == PARSER_UNAVAILABLE
    assert "AFFINDA" not in detail
    assert "AFFINDA_API_KEY" in caplog.text
    # the backup reader was tried and isn't configured in tests either
    assert "ANTHROPIC_API_KEY" in caplog.text


def test_rate_limit(client, monkeypatch):
    monkeypatch.setitem(limits.LIMITS, "parse", 2)
    payload = {"file": ("cv.pdf", b"%PDF-1.4", "application/pdf")}
    assert client.post("/parse", files=payload).status_code == 503  # 1
    assert client.post("/parse", files=payload).status_code == 503  # 2
    r = client.post("/parse", files=payload)
    assert r.status_code == 429


def test_rate_limit_keys_on_proxy_forwarded_ip(client, monkeypatch):
    """Behind Fly's proxy every request has the same socket address — the
    limiter must key on the forwarded client IP or all users share a bucket."""
    monkeypatch.setitem(limits.LIMITS, "parse", 1)
    payload = {"file": ("cv.pdf", b"%PDF-1.4", "application/pdf")}
    first = client.post(
        "/parse", files=payload, headers={"Fly-Client-IP": "203.0.113.7"}
    )
    assert first.status_code == 503  # past the limiter, into missing-creds
    exhausted = client.post(
        "/parse", files=payload, headers={"Fly-Client-IP": "203.0.113.7"}
    )
    assert exhausted.status_code == 429
    other_user = client.post(
        "/parse", files=payload, headers={"Fly-Client-IP": "198.51.100.9"}
    )
    assert other_user.status_code == 503  # a different user is not throttled


def test_rate_limiter_evicts_idle_clients():
    limits.take_slot("parse", "1.1.1.1")
    # age the entry past the window, then let any other request evict it
    limits._times["parse"]["1.1.1.1"][0] -= limits.RATE_WINDOW_SECONDS + 1
    limits.take_slot("parse", "2.2.2.2")
    assert "1.1.1.1" not in limits._times["parse"]


def test_disk_cache_off_keeps_cvs_off_disk(monkeypatch, tmp_path):
    """The production privacy promise: without DISK_CACHE, parses stay in
    memory only — nothing lands on disk."""
    monkeypatch.setenv("AFFINDA_API_KEY", "test-key")
    monkeypatch.setenv("AFFINDA_WORKSPACE_ID", "test-ws")
    monkeypatch.setenv("PARSE_CACHE_DIR", str(tmp_path))
    monkeypatch.setenv("DISK_CACHE", "false")
    monkeypatch.setattr(
        affinda,
        "_create_document",
        lambda b, f: {"data": {}, "meta": {"failed": False}},
    )
    asyncio.run(affinda.parse_cv(b"private cv bytes", "cv.pdf"))
    assert list(tmp_path.rglob("*")) == []
    # the bounded memory cache still prevents a paid re-parse
    monkeypatch.setattr(
        affinda, "_create_document", lambda b, f: pytest.fail("re-parsed cached bytes")
    )
    asyncio.run(affinda.parse_cv(b"private cv bytes", "cv.pdf"))


def test_cache_prevents_repeat_parses(monkeypatch, tmp_path):
    monkeypatch.setenv("AFFINDA_API_KEY", "test-key")
    monkeypatch.setenv("AFFINDA_WORKSPACE_ID", "test-ws")
    # keep test parses out of the real .cache/ (it survives on disk)
    monkeypatch.setenv("PARSE_CACHE_DIR", str(tmp_path))
    calls = {"n": 0}

    def fake_create(file_bytes, filename):
        calls["n"] += 1
        return {"data": {"summary": "hi"}, "meta": {"failed": False}}

    monkeypatch.setattr(affinda, "_create_document", fake_create)
    first = asyncio.run(affinda.parse_cv(b"same bytes", "a.pdf"))
    second = asyncio.run(affinda.parse_cv(b"same bytes", "b.pdf"))
    asyncio.run(affinda.parse_cv(b"other bytes", "c.pdf"))

    assert calls["n"] == 2  # same bytes hit the cache, new bytes don't
    assert first == second


def test_a_refused_parse_says_so_plainly_and_logs_where_to_look(
    monkeypatch, tmp_path, caplog
):
    """2026-12-22: Affinda returned 403 because the trial had ended, and the
    visitor-facing message confidently blamed "IDs from a different
    organization". Now the visitor gets one plain sentence and the log names
    the ids that were sent, both possible causes, and the check to run. The
    key never appears in either."""
    from azure.core.exceptions import HttpResponseError

    monkeypatch.setenv("AFFINDA_API_KEY", "secret-key-value")
    monkeypatch.setenv("AFFINDA_WORKSPACE_ID", "test-ws")
    monkeypatch.setenv("AFFINDA_DOC_TYPE_ID", "test-doctype")
    monkeypatch.setenv("PARSE_CACHE_DIR", str(tmp_path))
    monkeypatch.setenv("DISK_CACHE", "false")

    def refuse(_bytes, _name):
        error = HttpResponseError(message="Operation returned 'Forbidden'")
        error.status_code = 403
        raise error

    monkeypatch.setattr(affinda, "_create_document", refuse)
    with (
        caplog.at_level(logging.ERROR, logger="cvlinter.parser"),
        pytest.raises(ReadError) as raised,
    ):
        asyncio.run(affinda.parse_cv(b"%PDF-1.4 refused", "cv.pdf"))

    assert raised.value.status == 503
    assert raised.value.message == PARSER_UNAVAILABLE
    assert "test-ws" in caplog.text and "test-doctype" in caplog.text
    assert "trial" in caplog.text and "check_affinda.py" in caplog.text
    assert "secret-key-value" not in caplog.text


def _affinda(monkeypatch, tmp_path):
    monkeypatch.setenv("AFFINDA_API_KEY", "test-key")
    monkeypatch.setenv("AFFINDA_WORKSPACE_ID", "test-ws")
    monkeypatch.setenv("PARSE_CACHE_DIR", str(tmp_path))
    monkeypatch.setattr(
        affinda,
        "_create_document",
        lambda b, f: {"data": {}, "meta": {"failed": False}},
    )


def test_daily_cap_counts_real_calls_only(monkeypatch, tmp_path):
    """A busy launch day must not drain the Affinda account: past the cap,
    uploads go to the backup reader. Re-uploads are free, so they don't
    count."""
    monkeypatch.setattr("app.parsing.affinda.DAILY_CAP", 2)
    _affinda(monkeypatch, tmp_path)

    asyncio.run(affinda.parse_cv(b"one", "a.pdf"))
    asyncio.run(affinda.parse_cv(b"one", "a.pdf"))  # cache hit
    asyncio.run(affinda.parse_cv(b"two", "b.pdf"))
    with pytest.raises(ReadError) as refused:
        asyncio.run(affinda.parse_cv(b"three", "c.pdf"))
    assert refused.value.status == 503


@pytest.mark.parametrize("env_parser", ["", "own"])
def test_backup_reader_answers_when_affinda_cannot(monkeypatch, env_parser):
    """Out of credits, refused, unreachable or over the cap: the visitor gets
    a report from our own reader instead of an error."""
    calls: list[str] = []

    async def down(content, filename):
        calls.append("affinda")
        raise unavailable()

    async def own(content, filename):
        calls.append("own")
        return {"data": {"rawText": "x"}}

    monkeypatch.setenv("PARSER", env_parser)
    monkeypatch.setattr(read_cv_module.affinda, "parse_cv", down)
    monkeypatch.setattr(read_cv_module.own, "parse_cv", own)
    doc, used = asyncio.run(read_cv_module.read_cv(b"cv", "cv.pdf"))

    assert used == "own"
    assert doc == {"data": {"rawText": "x"}}
    # PARSER=own skips Affinda entirely
    assert calls == (["own"] if env_parser == "own" else ["affinda", "own"])


def test_the_report_says_which_reader_read_the_cv(client, monkeypatch):
    """The read score means less when our backup reader stood in for
    Affinda, so the report has to say which one it was."""
    from app.routes import parse as parse_route

    async def backup_read(content, filename):
        return {"data": {"rawText": "Jane Doe"}, "meta": {}}, "own"

    monkeypatch.setattr(parse_route, "read_cv", backup_read)
    r = client.post(
        "/parse", files={"file": ("cv.pdf", b"%PDF-1.4", "application/pdf")}
    )
    assert r.status_code == 200
    assert r.json()["reader"] == "own"

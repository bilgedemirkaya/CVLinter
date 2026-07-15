"""/parse endpoint validation, rate limiting, and the parse-service cache."""

import asyncio

import pytest

import main
from app.services.affinda_parser import AffindaParser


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
    big = b"x" * (main.MAX_FILE_SIZE + 1)
    r = client.post("/parse", files={"file": ("cv.pdf", big, "application/pdf")})
    assert r.status_code == 413


def test_missing_credentials_is_clear_503(client):
    r = client.post(
        "/parse", files={"file": ("cv.pdf", b"%PDF-1.4", "application/pdf")}
    )
    assert r.status_code == 503
    assert "AFFINDA_API_KEY" in r.json()["detail"]


def test_rate_limit(client, monkeypatch):
    monkeypatch.setattr(main, "RATE_LIMIT_PER_HOUR", 2)
    main._parse_times.clear()
    payload = {"file": ("cv.pdf", b"%PDF-1.4", "application/pdf")}
    assert client.post("/parse", files=payload).status_code == 503  # 1
    assert client.post("/parse", files=payload).status_code == 503  # 2
    r = client.post("/parse", files=payload)
    assert r.status_code == 429
    main._parse_times.clear()


def test_rate_limit_keys_on_proxy_forwarded_ip(client, monkeypatch):
    """Behind Fly's proxy every request has the same socket address — the
    limiter must key on the forwarded client IP or all users share a bucket."""
    monkeypatch.setattr(main, "RATE_LIMIT_PER_HOUR", 1)
    main._parse_times.clear()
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
    main._parse_times.clear()


def test_rate_limiter_evicts_idle_clients(monkeypatch):
    main._parse_times.clear()
    main._check_rate_limit("1.1.1.1", main._parse_times, 10, "parses")
    # age the entry past the window, then let any other request evict it
    main._parse_times["1.1.1.1"][0] -= main.RATE_WINDOW_SECONDS + 1
    main._check_rate_limit("2.2.2.2", main._parse_times, 10, "parses")
    assert "1.1.1.1" not in main._parse_times
    main._parse_times.clear()


def test_disk_cache_off_keeps_cvs_off_disk(monkeypatch, tmp_path):
    """The production privacy promise: without DISK_CACHE, parses stay in
    memory only — nothing lands on disk."""
    monkeypatch.setenv("AFFINDA_API_KEY", "test-key")
    monkeypatch.setenv("AFFINDA_WORKSPACE_ID", "test-ws")
    monkeypatch.setenv("PARSE_CACHE_DIR", str(tmp_path))
    monkeypatch.setenv("DISK_CACHE", "false")
    parser = AffindaParser()
    parser._create_document = lambda b, f: {"data": {}, "meta": {"failed": False}}
    asyncio.run(parser.parse_cv(b"private cv bytes", "cv.pdf"))
    assert list(tmp_path.rglob("*")) == []
    # the bounded memory cache still prevents a paid re-parse
    parser._create_document = lambda b, f: pytest.fail("re-parsed cached bytes")
    asyncio.run(parser.parse_cv(b"private cv bytes", "cv.pdf"))


def test_cache_prevents_repeat_parses(monkeypatch, tmp_path):
    monkeypatch.setenv("AFFINDA_API_KEY", "test-key")
    monkeypatch.setenv("AFFINDA_WORKSPACE_ID", "test-ws")
    # keep test parses out of the real .cache/ (it survives on disk)
    monkeypatch.setenv("PARSE_CACHE_DIR", str(tmp_path))
    parser = AffindaParser()
    calls = {"n": 0}

    def fake_create(file_bytes, filename):
        calls["n"] += 1
        return {"data": {"summary": "hi"}, "meta": {"failed": False}}

    parser._create_document = fake_create
    first = asyncio.run(parser.parse_cv(b"same bytes", "a.pdf"))
    second = asyncio.run(parser.parse_cv(b"same bytes", "b.pdf"))
    asyncio.run(parser.parse_cv(b"other bytes", "c.pdf"))

    assert calls["n"] == 2  # same bytes hit the cache, new bytes don't
    assert first == second

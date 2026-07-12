"""/parse endpoint validation, rate limiting, and the parse-service cache."""

import asyncio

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

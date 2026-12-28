"""Privacy promises that hold without anyone setting an env var."""

import asyncio
import inspect
import logging
from types import SimpleNamespace

import anthropic
import pytest
from pydantic import BaseModel, ValidationError

from app import cache
from app.claude import ClaudeError, ask_claude
from app.parsing import affinda
from app.parsing.errors import ReadError
from app.routes import export

CV_TEXT = "Jane Doe, jane.doe@example.com"


class Answer(BaseModel):
    count: int


def _client_that_raises(error: Exception):
    async def parse(**kw):
        raise error

    return SimpleNamespace(messages=SimpleNamespace(parse=parse))


def test_a_failed_ai_call_never_carries_cv_text(monkeypatch):
    """A validation error's message quotes the model's output, which can
    hold CV text. ClaudeError keeps only the error type."""
    try:
        Answer.model_validate({"count": CV_TEXT})
    except ValidationError as exc:
        error = exc
    monkeypatch.setattr(
        anthropic, "AsyncAnthropic", lambda **kw: _client_that_raises(error)
    )
    with pytest.raises(ClaudeError) as raised:
        asyncio.run(
            ask_claude(
                system="s", content=CV_TEXT, answer=Answer, effort="medium", timeout=1
            )
        )
    assert "jane" not in str(raised.value).lower()
    assert raised.value.__cause__ is None  # no traceback chain to log either


@pytest.mark.parametrize("site", ["lint", "match", "reader"])
def test_failure_logs_hold_no_cv_text(site, monkeypatch, caplog, sample_doc):
    from app.checks import llm
    from app.match import jd_match
    from app.parsing import own
    from app.parsing.mapper import map_resume

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setenv("CONTENT_LLM", "true")
    monkeypatch.setattr(
        anthropic,
        "AsyncAnthropic",
        lambda **kw: _client_that_raises(ValueError(CV_TEXT)),
    )
    parsed = map_resume(sample_doc)
    with caplog.at_level(logging.DEBUG):
        if site == "lint":
            asyncio.run(llm.detect_llm_content(parsed))
        elif site == "match":
            with pytest.raises(jd_match.JDMatchError):
                asyncio.run(jd_match.match_jd("x" * 200, parsed))
        else:
            monkeypatch.setattr(
                own,
                "extract_text",
                lambda b, e: SimpleNamespace(
                    text=CV_TEXT, scanned=False, page_widths=[600]
                ),
            )
            with pytest.raises(ReadError):
                asyncio.run(own.parse_cv(b"%PDF", "cv.pdf"))
    assert caplog.records, "the failure should be logged"
    assert "jane" not in caplog.text.lower()
    assert not any(r.exc_info for r in caplog.records)


def test_cached_results_expire(monkeypatch):
    monkeypatch.setenv("DISK_CACHE", "")  # memory only, as in production
    clock = [1000.0]
    monkeypatch.setattr(cache.time, "monotonic", lambda: clock[0])
    cache.store("jd", "k", {"a": 1})
    assert cache.cached("jd", "k") == {"a": 1}
    clock[0] += cache.MEMORY_TTL_SECONDS + 1
    assert cache.cached("jd", "k") is None


def test_affinda_deletes_cvs_unless_a_developer_keeps_them(monkeypatch):
    seen = {}

    class FakeAffinda:
        def __init__(self, **kw):
            pass

        def create_document(self, **kw):
            seen.update(kw)

    monkeypatch.setenv("AFFINDA_API_KEY", "k")
    monkeypatch.setenv("AFFINDA_WORKSPACE_ID", "w")
    monkeypatch.delenv("AFFINDA_KEEP_DOCUMENTS", raising=False)
    monkeypatch.setattr(affinda, "AffindaAPI", FakeAffinda)
    affinda._create_document(b"cv", "cv.pdf")
    assert seen["delete_after_parse"] is True

    monkeypatch.setenv("AFFINDA_KEEP_DOCUMENTS", "true")
    affinda._create_document(b"cv", "cv.pdf")
    assert seen["delete_after_parse"] is False


def test_pdf_routes_run_off_the_event_loop():
    """WeasyPrint blocks for seconds. As plain functions, FastAPI runs these
    on its thread pool, so one export can't stall every other request."""
    assert not inspect.iscoroutinefunction(export.export_pdf)
    assert not inspect.iscoroutinefunction(export.export_preview)


def test_oversized_json_bodies_are_refused(client):
    from main import MAX_JSON_BYTES

    big = '{"jd_text": "' + "x" * MAX_JSON_BYTES + '"}'
    json_type = {"content-type": "application/json"}
    r = client.post("/match", content=big, headers=json_type)
    assert r.status_code == 413
    # Misfire: a chunked body (no Content-Length) used to get a 400, not 413
    chunked = client.post("/match", content=iter([big.encode()]), headers=json_type)
    assert chunked.status_code == 413


def test_a_real_sized_body_passes_the_limit(client):
    r = client.post(
        "/lint/line",
        json={"text": "Built a payments service in Go", "kind": "bullet", "skills": []},
    )
    assert r.status_code == 200

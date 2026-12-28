"""LLM lint (2b): off by default, classification-only, cached, never breaks a parse."""

import asyncio

import pytest
from conftest import as_async

import app.checks.llm as llm_lint
from app.checks.llm import (
    BulletClassification,
    LintClassifications,
    detect_llm_content,
    llm_lint_enabled,
)
from app.claude import ClaudeError
from app.models import ParseResponse


def _parsed(bullets=None, end_date="Present"):
    return ParseResponse(
        contact={"name": "J", "email": "j@e.com"},
        work_experience=[
            {
                "employer": "Acme",
                "title": "Engineer",
                "end_date": end_date,
                "bullets": bullets
                or ["Maintained the deployment pipeline for the platform team"],
            }
        ],
    )


def _run(parsed):
    return asyncio.run(detect_llm_content(parsed))


@pytest.fixture
def enabled(monkeypatch, tmp_path):
    monkeypatch.setenv("CONTENT_LLM", "true")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("PARSE_CACHE_DIR", str(tmp_path))


def test_off_by_default(monkeypatch):
    monkeypatch.delenv("CONTENT_LLM", raising=False)
    assert not llm_lint_enabled()
    # must not even attempt a call
    monkeypatch.setattr(
        llm_lint,
        "_classify",
        as_async(lambda p: pytest.fail("called the API while disabled")),
    )
    assert _run(_parsed()) == []


def test_requires_api_key(monkeypatch):
    monkeypatch.setenv("CONTENT_LLM", "true")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    assert not llm_lint_enabled()


def test_maps_classifications_to_content_findings(enabled, monkeypatch):
    monkeypatch.setattr(
        llm_lint,
        "_classify",
        as_async(
            lambda p: LintClassifications(
                findings=[
                    BulletClassification(
                        role_index=0,
                        bullet_index=0,
                        rule="responsibility-phrasing",
                        note="maintenance duty, no outcome stated",
                    )
                ]
            )
        ),
    )
    findings = _run(_parsed())
    assert len(findings) == 1
    f = findings[0]
    assert f.lane == "content"
    assert f.rule == "responsibility-phrasing"
    assert f.severity == "warning"
    assert f.field_path == "work_experience[0].bullets[0]"
    assert "a duty, not a result" in f.message
    assert "maintenance duty" in f.message


def test_hallucinated_coordinates_ignored(enabled, monkeypatch):
    monkeypatch.setattr(
        llm_lint,
        "_classify",
        as_async(
            lambda p: LintClassifications(
                findings=[
                    BulletClassification(
                        role_index=7, bullet_index=0, rule="vague-claim", note="x"
                    ),
                    BulletClassification(
                        role_index=0, bullet_index=99, rule="vague-claim", note="x"
                    ),
                ]
            )
        ),
    )
    assert _run(_parsed()) == []


def test_weak_opener_bullets_not_double_flagged(enabled, monkeypatch):
    monkeypatch.setattr(
        llm_lint,
        "_classify",
        as_async(
            lambda p: LintClassifications(
                findings=[
                    BulletClassification(
                        role_index=0,
                        bullet_index=0,
                        rule="responsibility-phrasing",
                        note="x",
                    )
                ]
            )
        ),
    )
    # deterministic weak-opener rule already owns this bullet
    findings = _run(_parsed(bullets=["Responsible for maintaining the pipeline"]))
    assert findings == []


def test_tense_never_flagged_on_current_roles(enabled, monkeypatch):
    """Past tense in a current role is correct; enforced in code because the
    model doesn't reliably honor the prompt instruction."""
    monkeypatch.setattr(
        llm_lint,
        "_classify",
        as_async(
            lambda p: LintClassifications(
                findings=[
                    BulletClassification(
                        role_index=0,
                        bullet_index=0,
                        rule="tense-inconsistent",
                        note="x",
                    )
                ]
            )
        ),
    )
    assert _run(_parsed(end_date="Present")) == []
    assert len(_run(_parsed(end_date="2023-01-31"))) == 1


def test_unassessable_notes_are_non_findings(enabled, monkeypatch):
    """A note admitting the bullet couldn't be assessed must be dropped."""
    monkeypatch.setattr(
        llm_lint,
        "_classify",
        as_async(
            lambda p: LintClassifications(
                findings=[
                    BulletClassification(
                        role_index=0,
                        bullet_index=0,
                        rule="tense-inconsistent",
                        note="Bullet truncated mid-sentence; cannot assess tense",
                    ),
                    BulletClassification(
                        role_index=0,
                        bullet_index=0,
                        rule="vague-claim",
                        note="Bullet is fragment; cannot be assessed",
                    ),
                ]
            )
        ),
    )
    assert _run(_parsed(end_date="2023-01-31")) == []


def test_results_are_cached(enabled, monkeypatch):
    calls = {"n": 0}

    def fake_classify(payload):
        calls["n"] += 1
        return LintClassifications(
            findings=[
                BulletClassification(
                    role_index=0, bullet_index=0, rule="vague-claim", note="no evidence"
                )
            ]
        )

    monkeypatch.setattr(llm_lint, "_classify", as_async(fake_classify))
    parsed = _parsed(bullets=["Significantly improved system performance overall"])
    first = _run(parsed)
    second = _run(parsed)
    assert calls["n"] == 1  # second run served from cache
    assert [f.model_dump() for f in first] == [f.model_dump() for f in second]


def test_failure_degrades_to_empty(enabled, monkeypatch, caplog):
    def boom(payload):
        raise ClaudeError("APIConnectionError")

    monkeypatch.setattr(llm_lint, "_classify", as_async(boom))
    assert _run(_parsed()) == []
    assert "llm lint failed" in caplog.text


def test_no_bullets_no_call(enabled, monkeypatch):
    monkeypatch.setattr(
        llm_lint, "_classify", as_async(lambda p: pytest.fail("called with no bullets"))
    )
    parsed = ParseResponse(contact={"name": "J", "email": "j@e.com"})
    assert _run(parsed) == []


def test_long_notes_truncated(enabled, monkeypatch):
    monkeypatch.setattr(
        llm_lint,
        "_classify",
        as_async(
            lambda p: LintClassifications(
                findings=[
                    BulletClassification(
                        role_index=0, bullet_index=0, rule="vague-claim", note="x" * 500
                    )
                ]
            )
        ),
    )
    findings = _run(_parsed())
    assert len(findings[0].message) < 300


def test_no_call_once_the_daily_limit_is_reached(enabled, monkeypatch):
    from app import spend

    monkeypatch.setattr(spend, "_spent", (spend._today(), spend.DAILY_LIMIT_USD))
    monkeypatch.setattr(
        llm_lint, "_classify", as_async(lambda p: pytest.fail("called past the limit"))
    )
    assert _run(_parsed()) == []

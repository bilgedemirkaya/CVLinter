"""JD matching (Phase 3): honest gap analysis, citations validated in code,
cached, and never a stretch — "evidenced" requires a cited bullet."""

import asyncio

import pytest

import app.services.jd_match as jd_match
from app.models import ParseResponse
from app.services.jd_match import (
    JDMatchError,
    MatchClassifications,
    RequirementMatch,
    build_evidence_units,
    match_jd,
)

JD = "x" * 200  # content is irrelevant offline; length passes endpoint checks


def _parsed():
    return ParseResponse(
        contact={"name": "J", "email": "j@e.com"},
        summary="Senior engineer, 5 years at consumer scale",
        work_experience=[
            {
                "employer": "Acme",
                "title": "Engineer",
                "bullets": ["Built a CI/CD pipeline deploying 8 QA environments"],
            }
        ],
        projects=[{"name": "VisProbe", "description": "Robustness evaluation library"}],
        skills_flat=["Python", "Kubernetes"],
    )


def _run(jd, parsed):
    return asyncio.run(match_jd(jd, parsed))


@pytest.fixture
def enabled(monkeypatch, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("PARSE_CACHE_DIR", str(tmp_path))


def _classification(status, indices, requirement="CI/CD experience"):
    return MatchClassifications(
        requirements=[
            RequirementMatch(
                requirement=requirement,
                status=status,
                evidence_indices=indices,
                note="note",
            )
        ]
    )


def test_evidence_units_kinds_and_order():
    units = build_evidence_units(_parsed())
    kinds = [(u.kind, u.where) for u in units]
    assert kinds == [
        ("summary", "summary"),
        ("bullet", "Acme"),
        ("bullet", "Project — VisProbe"),
        ("skill", "skills"),
        ("skill", "skills"),
    ]
    assert [u.index for u in units] == [0, 1, 2, 3, 4]


def test_no_evidence_units_raises(enabled):
    empty = ParseResponse(contact={"name": "J", "email": "j@e.com"})
    with pytest.raises(JDMatchError):
        _run(JD, empty)


def test_disabled_without_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(JDMatchError):
        _run(JD, _parsed())


def test_evidenced_with_bullet_citation(enabled, monkeypatch):
    monkeypatch.setattr(
        jd_match, "_classify", lambda jd, u: _classification("evidenced", [1])
    )
    result = _run(JD, _parsed())
    row = result.requirements[0]
    assert row.status == "evidenced"
    assert row.evidence[0].text.startswith("Built a CI/CD pipeline")
    assert (result.evidenced, result.mentioned, result.missing) == (1, 0, 0)


def test_skill_only_citation_downgraded_to_mentioned(enabled, monkeypatch):
    """The honesty guard: a skills-list entry can never make a requirement
    'evidenced', whatever the model says."""
    monkeypatch.setattr(
        jd_match, "_classify", lambda jd, u: _classification("evidenced", [3])
    )
    result = _run(JD, _parsed())
    assert result.requirements[0].status == "mentioned"
    assert (result.evidenced, result.mentioned, result.missing) == (0, 1, 0)


def test_hallucinated_citations_become_missing(enabled, monkeypatch):
    monkeypatch.setattr(
        jd_match, "_classify", lambda jd, u: _classification("evidenced", [99])
    )
    result = _run(JD, _parsed())
    assert result.requirements[0].status == "missing"
    assert result.requirements[0].evidence == []


def test_duplicate_requirements_deduped(enabled, monkeypatch):
    dupes = MatchClassifications(
        requirements=[
            RequirementMatch(
                requirement="Python", status="mentioned", evidence_indices=[3], note=""
            ),
            RequirementMatch(
                requirement="python", status="mentioned", evidence_indices=[3], note=""
            ),
        ]
    )
    monkeypatch.setattr(jd_match, "_classify", lambda jd, u: dupes)
    assert len(_run(JD, _parsed()).requirements) == 1


def test_results_are_cached(enabled, monkeypatch):
    calls = {"n": 0}

    def fake_classify(jd, units):
        calls["n"] += 1
        return _classification("evidenced", [1])

    monkeypatch.setattr(jd_match, "_classify", fake_classify)
    first = _run(JD, _parsed())
    second = _run(JD, _parsed())
    assert calls["n"] == 1
    assert first == second
    # a different JD is a different cache entry
    _run(JD + "y", _parsed())
    assert calls["n"] == 2


def test_disk_cache_off_means_nothing_written(enabled, monkeypatch, tmp_path):
    """The production privacy promise: DISK_CACHE defaults off, and without
    it no CV-derived content ever touches disk."""
    monkeypatch.setenv("DISK_CACHE", "false")
    calls = {"n": 0}

    def fake_classify(jd, units):
        calls["n"] += 1
        return _classification("evidenced", [1])

    monkeypatch.setattr(jd_match, "_classify", fake_classify)
    _run(JD, _parsed())
    _run(JD, _parsed())
    assert calls["n"] == 2  # no disk cache to serve the repeat
    assert list(tmp_path.rglob("*")) == []


def test_failure_raises_match_error(enabled, monkeypatch):
    def boom(jd, units):
        raise RuntimeError("api unreachable")

    monkeypatch.setattr(jd_match, "_classify", boom)
    with pytest.raises(JDMatchError):
        _run(JD, _parsed())


# --- endpoint ---------------------------------------------------------------


def _body(jd_text=JD):
    return {"jd_text": jd_text, "cv": _parsed().model_dump()}


def test_endpoint_rejects_short_jd(client):
    r = client.post("/match", json=_body("hire me"))
    assert r.status_code == 400


def test_endpoint_rejects_huge_jd(client):
    r = client.post("/match", json=_body("x" * 20_001))
    assert r.status_code == 413


def test_endpoint_503_when_unconfigured(client, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    r = client.post("/match", json=_body())
    assert r.status_code == 503


def test_endpoint_422_when_cv_empty(client, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    empty = ParseResponse(contact={"name": "J", "email": "j@e.com"})
    r = client.post("/match", json={"jd_text": JD, "cv": empty.model_dump()})
    assert r.status_code == 422


def test_endpoint_happy_path_and_502(client, enabled, monkeypatch):
    monkeypatch.setattr(
        jd_match, "_classify", lambda jd, u: _classification("evidenced", [1])
    )
    r = client.post("/match", json=_body())
    assert r.status_code == 200
    data = r.json()
    assert data["evidenced"] == 1
    assert data["requirements"][0]["evidence"][0]["where"] == "Acme"

    def boom(jd, units):
        raise RuntimeError("down")

    monkeypatch.setattr(jd_match, "_classify", boom)
    r = client.post("/match", json=_body(JD + "z"))  # dodge the cache
    assert r.status_code == 502

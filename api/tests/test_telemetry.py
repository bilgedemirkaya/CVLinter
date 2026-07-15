"""Telemetry emits aggregate facts only — never CV content."""

import logging

from app.services.findings import detect_signals
from app.services.jd_match import EvidenceUnit, JDMatchResult, MatchedRequirement
from app.services.mapper import map_resume
from app.services.score import compute_score
from app.services.telemetry import log_match_metrics, log_parse_metrics


def test_metrics_line_is_aggregate_only(sample_doc, caplog):
    parsed = map_resume(sample_doc)
    parsed.findings = detect_signals(sample_doc, parsed)
    parsed.score = compute_score(parsed)

    with caplog.at_level(logging.INFO, logger="cvlinter.telemetry"):
        log_parse_metrics(parsed, ".pdf", 12.3)

    line = caplog.text
    assert "parse_metrics" in line
    assert "file_type=pdf" in line
    assert "score=85" in line
    assert "method=parse-score/v2" in line
    assert "parse.skills.error:6" in line  # rule-family counts, no indices or values

    # the PII guard: nothing from the CV itself may appear
    for content in (
        parsed.contact.name,
        parsed.contact.email,
        "Chess.com",  # employer
        "Northeastern",  # institution
        "Vercel",  # a skill the signals mention by name
        "Jordan_Resume",  # filename
    ):
        assert content not in line, f"CV content leaked into telemetry: {content}"


def test_match_metrics_are_aggregate_only(caplog):
    result = JDMatchResult(
        requirements=[
            MatchedRequirement(
                requirement="Kubernetes in production",
                status="evidenced",
                evidence=[
                    EvidenceUnit(
                        index=1,
                        kind="bullet",
                        where="Chess.com",
                        text="Migrated the fleet to Kubernetes",
                    )
                ],
                note="fleet migration bullet",
            )
        ],
        evidenced=1,
        mentioned=0,
        missing=0,
    )
    with caplog.at_level(logging.INFO, logger="cvlinter.telemetry"):
        log_match_metrics(result, 2.5)

    line = caplog.text
    assert "match_metrics" in line
    assert "evidenced=1" in line
    # the PII guard: neither JD requirements nor CV content may appear
    for content in ("Kubernetes", "Chess.com", "Migrated", "fleet"):
        assert content not in line, f"content leaked into telemetry: {content}"


def test_telemetry_never_raises(caplog):
    """A malformed response must log a failure, not break the parse."""
    with caplog.at_level(logging.INFO, logger="cvlinter.telemetry"):
        log_parse_metrics(None, ".pdf", 1.0)  # type: ignore[arg-type]
    assert "telemetry failed" in caplog.text

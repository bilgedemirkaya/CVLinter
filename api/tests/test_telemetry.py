"""Telemetry emits aggregate facts only — never CV content."""

import logging

from app.services.findings import detect_signals
from app.services.mapper import map_resume
from app.services.score import compute_score
from app.services.telemetry import log_parse_metrics


def test_metrics_line_is_aggregate_only(sample_doc, caplog):
    parsed = map_resume(sample_doc)
    parsed.findings = detect_signals(sample_doc, parsed)
    parsed.score = compute_score(parsed)

    with caplog.at_level(logging.INFO, logger="cvlinter.telemetry"):
        log_parse_metrics(parsed, ".pdf", "affinda", 12.3)

    line = caplog.text
    assert "parse_metrics" in line
    assert "file_type=pdf" in line
    assert "parser=affinda" in line
    assert "score=94" in line
    assert "method=parse-score/v5" in line
    # keyed by rule id (app/rules.py), which is what per-rule precision
    # tracking needs; still counts only, no indices or values
    assert "parse.missing-phone.warning:1" in line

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


def test_telemetry_never_raises(caplog):
    """A malformed response must log a failure, not break the parse."""
    with caplog.at_level(logging.INFO, logger="cvlinter.telemetry"):
        log_parse_metrics(None, ".pdf", "affinda", 1.0)  # type: ignore[arg-type]
    assert "telemetry failed" in caplog.text

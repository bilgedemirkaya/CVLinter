"""Anonymous parse telemetry: one structured log line per parse.

Aggregate facts about how detection and scoring behaved — which rules fired,
at what severity, what the sections scored. Never CV content: no names, no
employers, no skills, no text, no filenames. This is how the provisional
scoring constants get calibrated against real traffic without storing
anyone's CV. Disclosed on /guide.
"""

import logging
from collections import Counter

from app.match.models import JDMatchResult
from app.models import ParseResponse

logger = logging.getLogger("cvlinter.telemetry")


def log_parse_metrics(
    parsed: ParseResponse, file_ext: str, parser: str, duration_s: float
) -> None:
    try:
        score = parsed.score
        sections = (
            ",".join(f"{s.section[:4]}:{s.score}" for s in score.sections)
            if score
            else ""
        )
        # Keyed by rule id, never by field path: no indices, no values.
        signal_counts = Counter(
            f"{s.lane}.{s.rule}.{s.severity}" for s in parsed.findings
        )
        signals = ",".join(f"{k}:{v}" for k, v in sorted(signal_counts.items()))
        logger.info(
            "parse_metrics file_type=%s parser=%s score=%s grade=%s method=%s "
            "sections=%s signals=%s advisories=%d duration=%.1fs",
            file_ext.lstrip("."),
            parser,
            score.overall if score else "-",
            score.grade if score else "-",
            score.method_version if score else "-",
            sections,
            signals or "-",
            len(score.advisories) if score else 0,
            duration_s,
        )
    except Exception as exc:
        # metrics must never break a parse, and only
        # the error type is logged: a message could quote CV text
        logger.error("telemetry failed: %s", type(exc).__name__)


def log_export_metrics(fix_count: int, pdf_bytes: int, duration_s: float) -> None:
    try:
        logger.info(
            "export_metrics fixes=%d bytes=%d duration=%.1fs",
            fix_count,
            pdf_bytes,
            duration_s,
        )
    except Exception as exc:
        # metrics must never break an export, and only
        # the error type is logged: a message could quote CV text
        logger.error("telemetry failed: %s", type(exc).__name__)


def log_match_metrics(result: JDMatchResult, duration_s: float) -> None:
    """Counts only: never the job post, never a line of the CV."""
    try:
        logger.info(
            "match_metrics asks=%d have=%d listed=%d close=%d missing=%d "
            "method=%s duration=%.1fs",
            len(result.asks),
            result.have,
            result.listed,
            result.close,
            result.missing,
            result.method_version,
            duration_s,
        )
    except Exception as exc:
        # metrics must never break a match, and only
        # the error type is logged: a message could quote CV text
        logger.error("telemetry failed: %s", type(exc).__name__)


def log_flag(rule: str, reader: str) -> None:
    """A user marked one problem as wrong. The rule id and reader only."""
    logger.info("flag_metrics rule=%s reader=%s", rule, reader)

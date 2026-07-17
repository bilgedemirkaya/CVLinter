"""Anonymous parse telemetry: one structured log line per parse.

Aggregate facts about how detection and scoring behaved — which rules fired,
at what severity, what the sections scored. Never CV content: no names, no
employers, no skills, no text, no filenames. This is how the provisional
scoring constants get calibrated against real traffic without storing
anyone's CV. Disclosed on /methodology.
"""

import logging
from collections import Counter

from app.models import ParseResponse
from app.services.jd_match import JDMatchResult

logger = logging.getLogger("cvlinter.telemetry")


def _rule_key(field_path: str) -> str:
    """Collapse a field path to its rule family: 'work_experience[0].dates'
    -> 'dates', 'skills[3]' -> 'skills'. No indices, no values."""
    tail = field_path.split(".")[-1]
    return tail.split("[")[0]


def log_parse_metrics(parsed: ParseResponse, file_ext: str, duration_s: float) -> None:
    try:
        score = parsed.score
        sections = (
            ",".join(f"{s.section[:4]}:{s.score}" for s in score.sections)
            if score
            else ""
        )
        signal_counts = Counter(
            f"{s.lane}.{s.rule or _rule_key(s.field_path)}.{s.severity}"
            for s in parsed.findings
        )
        signals = ",".join(f"{k}:{v}" for k, v in sorted(signal_counts.items()))
        logger.info(
            "parse_metrics file_type=%s score=%s grade=%s method=%s "
            "sections=%s signals=%s advisories=%d duration=%.1fs",
            file_ext.lstrip("."),
            score.overall if score else "-",
            score.grade if score else "-",
            score.method_version if score else "-",
            sections,
            signals or "-",
            len(score.advisories) if score else 0,
            duration_s,
        )
    except Exception:
        # metrics must never break a parse
        logger.exception("telemetry failed")


def log_match_metrics(result: JDMatchResult, duration_s: float) -> None:
    try:
        logger.info(
            "match_metrics requirements=%d evidenced=%d mentioned=%d "
            "missing=%d method=%s duration=%.1fs",
            len(result.requirements),
            result.evidenced,
            result.mentioned,
            result.missing,
            result.method_version,
            duration_s,
        )
    except Exception:
        # metrics must never break a match
        logger.exception("telemetry failed")


def log_revision_metrics(rule: str, ok: bool, duration_s: float) -> None:
    try:
        logger.info(
            "revision_metrics rule=%s ok=%s duration=%.1fs", rule, ok, duration_s
        )
    except Exception:
        # metrics must never break a revision
        logger.exception("telemetry failed")


def log_export_metrics(fix_count: int, pdf_bytes: int, duration_s: float) -> None:
    try:
        logger.info(
            "export_metrics fixes=%d bytes=%d duration=%.1fs",
            fix_count,
            pdf_bytes,
            duration_s,
        )
    except Exception:
        # metrics must never break an export
        logger.exception("telemetry failed")

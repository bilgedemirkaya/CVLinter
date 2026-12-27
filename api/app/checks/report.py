"""Every deterministic finding for a parsed CV, in one place.

/parse, the sample report, the corpus script and the tests all build the
report from this, so a new kind of check can't reach one and miss another.
The LLM lint is added separately by /parse (async, optional).
"""

from typing import Any

from app.checks.content import detect_content
from app.checks.parse_signals import detect_signals
from app.checks.profile import detect_profile
from app.models import Finding, ParseResponse, Profile


def deterministic_findings(doc: dict[str, Any], parsed: ParseResponse) -> list[Finding]:
    """Both lanes, judged without the candidate's answers. The answers arrive
    while the parse runs and are applied by POST /recheck."""
    return (
        detect_signals(doc, parsed)
        + detect_content(doc, parsed)
        + detect_profile(doc, parsed, Profile())
    )

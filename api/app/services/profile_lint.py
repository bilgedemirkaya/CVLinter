"""Content rules whose answer depends on who the candidate is.

The candidate can tell us their level and the kind of role they're applying
for. These are the only rules that read those answers, kept apart so that
changing an answer re-runs exactly these and nothing else (POST /recheck).
With no answers they judge the CV the way the report always has.

Content lane only: none of this ever touches the parse score.
"""

import re
from typing import Any

from app.models import Finding, ParseResponse, Profile, Severity, TargetRole
from app.services.content_lint import HAS_METRIC, content_finding

# Every rule this module emits. /recheck drops these from a report and
# recomputes them; any other finding passes through untouched.
PROFILE_RULES = frozenset(
    {"no-metric", "page-count", "no-projects", "off-target-title"}
)

ROLE_LABELS: dict[TargetRole, str] = {
    "frontend": "frontend",
    "backend": "backend",
    "fullstack": "full-stack",
    "mobile": "mobile",
    "ml": "ML",
    "devops": "DevOps",
}

# How a title or summary names a role. Generic titles ("Software Engineer")
# name none, and a CV that names no role is never called off target.
_ROLE_WORDS: dict[TargetRole, re.Pattern[str]] = {
    "frontend": re.compile(r"\bfront[- ]?end\b", re.IGNORECASE),
    "backend": re.compile(r"\bback[- ]?end\b", re.IGNORECASE),
    "fullstack": re.compile(r"\bfull[- ]?stack\b", re.IGNORECASE),
    "mobile": re.compile(r"\b(mobile|ios|android)\b", re.IGNORECASE),
    "ml": re.compile(
        r"\b(machine learning|ml|ai engineer|data scientist)\b", re.IGNORECASE
    ),
    "devops": re.compile(
        r"\b(devops|sre|site reliability|infrastructure|platform engineer)\b",
        re.IGNORECASE,
    ),
}

# Full-stack covers both halves: a full-stack CV is on target for frontend
# and backend roles, and either half is on target for a full-stack role.
ALSO_ON_TARGET: dict[TargetRole, frozenset[TargetRole]] = {
    "frontend": frozenset({"fullstack"}),
    "backend": frozenset({"fullstack"}),
    "fullstack": frozenset({"frontend", "backend"}),
}


def _page_count(doc: dict[str, Any]) -> int:
    pages = (doc.get("meta") or {}).get("pages")
    return len(pages) if isinstance(pages, list) else 0


def _page_findings(doc: dict[str, Any], profile: Profile) -> list[Finding]:
    pages = _page_count(doc)
    junior = profile.level == "junior"
    limit = 1 if junior else 2
    if pages <= limit:
        return []
    message = (
        f"Your CV is {pages} pages. For a junior role, one page is the norm."
        if junior
        else f"Your CV is {pages} pages. Engineering CVs are conventionally 1 or 2."
    )
    return [
        content_finding(
            "page-count",
            "document",
            "info",
            pages,
            message,
            "Readers skim page one. Extra pages water down your best work.",
            per_item=False,
        )
    ]


def _metric_findings(parsed: ParseResponse, profile: Profile) -> list[Finding]:
    # Early in a career, numbers are harder to come by and expected less.
    severity: Severity = "info" if profile.level == "junior" else "warning"
    findings = []
    for i, job in enumerate(parsed.work_experience):
        if (
            job.is_open_source_credit
            or len(job.bullets) < 2
            or any(HAS_METRIC.search(b) for b in job.bullets)
        ):
            continue
        label = job.employer or job.title or f"role {i + 1}"
        findings.append(
            content_finding(
                "no-metric",
                f"work_experience[{i}].bullets",
                severity,
                label,
                f"No bullet under {label} has a number in it.",
                "Numbers make a claim believable: users, speed, money, "
                "time saved, anything you can count.",
            )
        )
    return findings


def _project_findings(parsed: ParseResponse, profile: Profile) -> list[Finding]:
    if profile.level != "junior" or parsed.projects:
        return []
    return [
        content_finding(
            "no-projects",
            "projects",
            "warning",
            None,
            "Your CV has no projects section.",
            "Early in a career, projects are the main proof of what you can "
            "build. They carry the weight work history can't yet.",
            per_item=False,
        )
    ]


def _first_sentence(text: str) -> str:
    return re.split(r"(?<=[.!?])\s", text.strip(), maxsplit=1)[0]


def roles_named(text: str) -> set[TargetRole]:
    """The kinds of role a title or sentence names; empty for a generic
    "Software Engineer"."""
    return {role for role, words in _ROLE_WORDS.items() if words.search(text)}


def _target_findings(parsed: ParseResponse, profile: Profile) -> list[Finding]:
    """The latest title and the summary's opening line are what a recruiter
    reads first. If they name a kind of role and it isn't the one being
    applied for, say so once."""
    target = profile.role
    if target is None:
        return []
    on_target = {target} | ALSO_ON_TARGET.get(target, frozenset())
    latest = parsed.work_experience[0].title if parsed.work_experience else None
    candidates = [
        ("work_experience[0].title", "your latest title reads", latest or ""),
        ("summary", "your summary opens with", _first_sentence(parsed.summary or "")),
    ]
    for path, phrase, text in candidates:
        named = roles_named(text)
        if named and not named & on_target:
            quoted = text if len(text) <= 60 else text[:57].rstrip() + "..."
            return [
                content_finding(
                    "off-target-title",
                    path,
                    "info",
                    text[:60],
                    f"You're applying for {ROLE_LABELS[target]} roles, but "
                    f'{phrase} "{quoted}".',
                    "A recruiter decides in seconds whether a CV fits the role. "
                    "Keep the titles you held, and use your summary to say what "
                    "you're aiming for.",
                )
            ]
    return []


def detect_profile(
    doc: dict[str, Any], parsed: ParseResponse, profile: Profile
) -> list[Finding]:
    return (
        _metric_findings(parsed, profile)
        + _project_findings(parsed, profile)
        + _target_findings(parsed, profile)
        + _page_findings(doc, profile)
    )

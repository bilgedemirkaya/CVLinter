"""The user's edits applied to a parse: approved fixes and bullet order.
Both return a copy; the parse the browser holds is never changed.
"""

from collections.abc import Mapping

from app.checks.text_match import (
    fix_map,
    project_label,
    role_label,
)
from app.export.document import shown_text
from app.models import (
    ApprovedFix,
    ParseResponse,
)


def apply_fixes(parsed: ParseResponse, fixes: list[ApprovedFix]) -> ParseResponse:
    """A copy of the parse with approved revisions swapped in, matched on the
    exact original text WITHIN the entry it belongs to. Unmatched fixes are
    ignored: they can only come from a stale client.

    Scoped by entry for the same reason the renderer is: two roles can carry
    identical text, and a global swap would rewrite both."""
    if not fixes:
        return parsed
    overrides = fix_map(fixes)

    updated = parsed.model_copy(deep=True)
    for job in updated.work_experience:
        where = role_label(job.employer, job.title)
        job.bullets = [shown_text(b, where, overrides) for b in job.bullets]
    for project in updated.projects:
        where = project_label(project.name)
        project.bullets = [shown_text(b, where, overrides) for b in project.bullets]
        if project.description:
            project.description = shown_text(project.description, where, overrides)
    if updated.summary:
        updated.summary = shown_text(updated.summary, "summary", overrides)
    return updated


def _ordered(bullets: list[str], order: list[str]) -> list[str]:
    """Bullets in the wanted order: the ones `order` names first, as it
    lists them, then the rest as they were. Text the entry doesn't have
    (a stale client) is ignored."""
    first = [b for b in dict.fromkeys(order) if b in bullets]
    return first + [b for b in bullets if b not in first]


def apply_bullet_order(
    parsed: ParseResponse, bullet_order: Mapping[str, list[str]]
) -> ParseResponse:
    """A copy with each entry's bullets moved as the user asked ("move the
    ones this job cares about to the top"). Keyed by original text, so it
    runs before apply_fixes and an edited bullet keeps its place."""
    if not bullet_order:
        return parsed
    updated = parsed.model_copy(deep=True)
    for job in updated.work_experience:
        order = bullet_order.get(role_label(job.employer, job.title))
        if order:
            job.bullets = _ordered(job.bullets, order)
    for project in updated.projects:
        order = bullet_order.get(project_label(project.name))
        if order:
            project.bullets = _ordered(project.bullets, order)
    return updated

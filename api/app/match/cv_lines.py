"""The CV as numbered, citable lines, and the timeline the model reads
years from.
"""

from app.checks.content import split_skill_items
from app.checks.misread import misread_roles
from app.checks.text_match import (
    fix_map,
    project_label,
    revision_for,
    role_label,
    without_bold,
)
from app.export.document import skills_rows
from app.match.models import CVLine, LineKind
from app.models import ApprovedFix, ParseResponse

MAX_LINE_CHARS = 300  # per CV line, keeps the call bounded on huge CVs


def build_cv_lines(
    parsed: ParseResponse, fixes: list[ApprovedFix] | None = None
) -> list[CVLine]:
    """The CV as numbered lines for the model. With fixes, each line reads
    as the user edited it (deleted lines drop out), while `bullet` keeps the
    original text: tailoring keys on it, like the preview and the export."""
    lines: list[CVLine] = []
    overrides = fix_map(fixes or [])

    def shown(original: str, where: str) -> str:
        revised = revision_for(original, where, overrides)
        return original if revised is None else without_bold(revised)

    def add(
        kind: LineKind,
        where: str,
        text: str,
        entry: str | None = None,
        bullet: str | None = None,
    ) -> None:
        if text.strip():
            lines.append(
                CVLine(
                    index=len(lines),
                    kind=kind,
                    where=where,
                    text=text.strip()[:MAX_LINE_CHARS],
                    entry=entry,
                    bullet=bullet,
                )
            )

    if parsed.summary:
        add("summary", "summary", shown(parsed.summary, "summary"))
    misread = misread_roles(parsed)
    for i, job in enumerate(parsed.work_experience):
        where = job.employer or job.title or "work experience"
        entry = role_label(job.employer, job.title)
        for bullet in job.bullets:
            # a misread bullet still shows what they did, but tailoring
            # mustn't move or cut the parser's half sentences
            add(
                "work",
                where,
                shown(bullet, entry),
                entry,
                None if i in misread else bullet,
            )
    for project in parsed.projects:
        where = f"Project: {project.name}" if project.name else "Projects"
        entry = project_label(project.name)
        if project.description:
            add("work", where, shown(project.description, entry), entry)
        for bullet in project.bullets:
            add("work", where, shown(bullet, entry), entry, bullet)
    # the skills section as written and then edited, not the parser's
    # renamed or inferred list ("Python (Programming Language)")
    for row in skills_rows(parsed, overrides):
        for item in split_skill_items(without_bold(row)):
            add("skill", "skills", item)
    return lines


def cv_timeline(parsed: ParseResponse) -> dict:
    """Dates the model needs to judge "5+ years of X": each job's span and
    the total. Lines alone carry no dates, so without this every years ask
    came back missing (sample CV, 7.5 years, 2026-12-26)."""
    return {
        "total_years": parsed.pay_inputs.years_experience,
        "jobs": [
            {
                "where": job.employer or job.title or "work experience",
                "title": job.title,
                "dates": f"{job.start_date or '?'} to {job.end_date or '?'}",
            }
            for job in parsed.work_experience
        ],
    }


def latest_title(
    parsed: ParseResponse, fixes: list[ApprovedFix] | None = None
) -> str | None:
    """The most recent job title, as the user last edited it."""
    job = next((j for j in parsed.work_experience if j.title), None)
    if job is None or job.title is None:
        return None
    where = role_label(job.employer, job.title)
    revised = revision_for(job.title, where, fix_map(fixes or []))
    return job.title if revised is None else (without_bold(revised).strip() or None)

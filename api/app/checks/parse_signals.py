"""Mis-parse detection: inspect the raw Affinda output and flag fields that
were likely read wrong.

Heuristics for what the parser gets wrong: swapped fields, missing
essentials, merged or split entries. The parser's own confidence is not
used: across 31 CVs it flagged 33 fields, nearly all read correctly
("Computer Science" at 53%), so it was noise the user couldn't act on.

Messages are user-facing: plain, precise, non-alarming.
"""

import re
from typing import Any

from app.checks.misread import misread_roles
from app.checks.text_match import URL_PATTERN, URL_TRAILING
from app.models import Finding, ParseResponse, Project, Severity
from app.parsing.mapper import projects_listed_vs_returned
from app.rules import fix_hint

_TITLE_WORDS = re.compile(
    r"\b(engineer|developer|manager|architect|analyst|designer|scientist|"
    r"consultant|director|lead|intern|administrator)\b",
    re.IGNORECASE,
)
_COMPANY_SUFFIX = re.compile(
    r"\b(inc|ltd|llc|gmbh|corp)\.?$|\.(com|io|ai|dev)\b", re.IGNORECASE
)


def parse_finding(
    rule: str,
    field_path: str,
    severity: Severity,
    detected: Any,
    message: str,
    *,
    per_item: bool = False,
) -> Finding:
    return Finding(
        rule=rule,
        fix_hint=fix_hint(rule),
        field_path=field_path,
        severity=severity,
        detected_value=str(detected) if detected is not None else "(empty)",
        message=message,
        affects_single_item=per_item,
    )


def _contact_signals(parsed: ParseResponse) -> list[Finding]:
    signals = []
    contact = parsed.contact
    if not contact.name:
        signals.append(
            parse_finding(
                "missing-name",
                "contact.name",
                "error",
                None,
                "We couldn't find your name.",
            )
        )
    if not contact.email:
        signals.append(
            parse_finding(
                "missing-email",
                "contact.email",
                "error",
                None,
                "We couldn't find an email address.",
            )
        )
    if not contact.phone:
        signals.append(
            parse_finding(
                "missing-phone",
                "contact.phone",
                "warning",
                None,
                "We couldn't find a phone number.",
            )
        )
    if not contact.location:
        signals.append(
            parse_finding(
                "missing-location",
                "contact.location",
                "info",
                None,
                "We couldn't find a location.",
            )
        )
    return signals


def _work_signals(parsed: ParseResponse) -> list[Finding]:
    signals = []
    for i, job in enumerate(parsed.work_experience):
        path = f"work_experience[{i}]"
        label = job.employer or job.title or f"entry {i + 1}"

        if job.employer and _TITLE_WORDS.search(job.employer):
            signals.append(
                parse_finding(
                    "employer-title-swap",
                    f"{path}.employer",
                    "error",
                    job.employer,
                    f'"{job.employer}" was extracted as an employer, but it '
                    "reads like a job title. Likely cause: your title and "
                    "company sit on the same line.",
                    per_item=True,
                )
            )
        if job.title and _COMPANY_SUFFIX.search(job.title):
            signals.append(
                parse_finding(
                    "employer-title-swap",
                    f"{path}.title",
                    "error",
                    job.title,
                    f'"{job.title}" was read as your job title, but it '
                    "looks like a company name.",
                    per_item=True,
                )
            )
        credit = job.is_open_source_credit  # undated and bulletless by nature
        if not credit and not job.start_date and not job.end_date:
            signals.append(
                parse_finding(
                    "missing-role-dates",
                    f"{path}.dates",
                    "warning",
                    None,
                    f"We couldn't find dates for {label}.",
                    per_item=True,
                )
            )
        if not job.bullets and not credit:
            signals.append(
                parse_finding(
                    "empty-role",
                    f"{path}.bullets",
                    "warning",
                    None,
                    f"We couldn't find any bullet points for {label}.",
                    per_item=True,
                )
            )
        elif any(len(b) < 20 for b in job.bullets):
            short = next(b for b in job.bullets if len(b) < 20)
            signals.append(
                parse_finding(
                    "fragmented-bullets",
                    f"{path}.bullets",
                    "info",
                    short,
                    f'A bullet under {label} came out very short ("{short}"). '
                    "It may have been split in the middle of a line.",
                    per_item=True,
                )
            )
    return signals


def _misread_bullet_signals(parsed: ParseResponse) -> list[Finding]:
    signals = []
    for i, (joined, cut) in misread_roles(parsed).items():
        job = parsed.work_experience[i]
        label = job.employer or job.title or f"entry {i + 1}"
        parts = []
        if joined:
            parts.append("joined some of your bullets together")
        if cut:
            parts.append("cut a bullet in the middle")
        signals.append(
            parse_finding(
                "misread-bullets",
                f"work_experience[{i}].bullets",
                "error",
                job.bullets[0] if job.bullets else None,
                f"Under {label}, the parser {' and '.join(parts)}. "
                "Hiring software sees your bullets this way.",
                per_item=True,
            )
        )
    return signals


def _education_signals(parsed: ParseResponse) -> list[Finding]:
    signals = []
    for i, edu in enumerate(parsed.education):
        path = f"education[{i}]"
        if edu.is_fragment():
            # one finding that says what happened, instead of "add dates" and
            # "add a degree" advice about an entry the candidate never wrote
            signals.append(
                parse_finding(
                    "education-fragment",
                    path,
                    "warning",
                    edu.line or edu.degree,
                    f'"{edu.line or edu.degree}" was read as an education entry. '
                    "It has no school or dates, so it was likely pulled from "
                    "another part of your CV.",
                    per_item=True,
                )
            )
            continue
        label = edu.institution or f"entry {i + 1}"
        if not edu.start_date and not edu.end_date:
            signals.append(
                parse_finding(
                    "missing-education-dates",
                    f"{path}.dates",
                    "warning",
                    None,
                    f"We couldn't find dates for {label}.",
                    per_item=True,
                )
            )
        if not edu.degree and not edu.field_of_study:
            signals.append(
                parse_finding(
                    "unparsed-degree",
                    f"{path}.degree",
                    "warning",
                    None,
                    f"We couldn't read a degree or subject for {label}.",
                    per_item=True,
                )
            )
    return signals


def _duplicate_signals(parsed: ParseResponse) -> list[Finding]:
    """Flag entries that appear twice in the structured output.

    Two possible causes we can't yet tell apart: the document genuinely lists
    the entry twice (a content mistake worth fixing), or the parser split one
    entry in two (a parse failure). Warning severity, and the message names
    both. Keys are deliberately strict (institution+degree,
    employer+title+dates) so legitimate repeats — a BS and an MS from the
    same school, a return stint at the same company — never match.
    """
    signals = []

    seen_edu: dict[tuple[str, str], str] = {}
    for i, edu in enumerate(parsed.education):
        if not edu.institution:
            continue
        edu_key = (edu.institution.lower(), (edu.degree or "").lower())
        if edu_key in seen_edu:
            signals.append(
                parse_finding(
                    "duplicate-entry",
                    f"education[{i}].institution",
                    "warning",
                    edu.institution,
                    f"{edu.institution} appears twice in education. Either "
                    "your CV lists it twice, worth removing one, or the "
                    "software split one entry in two.",
                    per_item=True,
                )
            )
        else:
            seen_edu[edu_key] = edu.institution

    seen_work: set[tuple[str, str, str, str]] = set()
    for i, job in enumerate(parsed.work_experience):
        if not job.employer:
            continue
        work_key = (
            job.employer.lower(),
            (job.title or "").lower(),
            job.start_date or "",
            job.end_date or "",
        )
        if work_key in seen_work:
            signals.append(
                parse_finding(
                    "duplicate-entry",
                    f"work_experience[{i}].employer",
                    "warning",
                    job.employer,
                    f"The {job.title or ''} role at {job.employer} appears "
                    "twice. Either your CV lists it twice, worth removing "
                    "one, or the software split one entry in two.",
                    per_item=True,
                )
            )
        else:
            seen_work.add(work_key)

    return signals


_SEVERITY_ORDER = {"error": 0, "warning": 1, "info": 2}


def _foreign_links(project: Project) -> list[str]:
    """Links in the entry's own text that are not the entry's own link.

    A project describes itself and links to itself. A link to something else
    inside its text means the entry absorbed a neighbour: the parser missed
    the next project's heading and appended it here. Measured over the
    corpus: 0 of 23 CVs with projects trip this, and it catches the live
    misfire from 2026-08-11 where two projects merged and one name was lost.
    """
    own = (project.url or "").rstrip(URL_TRAILING)
    text = " ".join([project.description or "", *project.bullets])
    found = {m.group().rstrip(URL_TRAILING) for m in URL_PATTERN.finditer(text)}
    return sorted(found - {own})


def _project_signals(data: dict[str, Any], parsed: ParseResponse) -> list[Finding]:
    signals = []
    # The mapper re-segments a merged projects section from the CV's own text,
    # so parsed.projects can look right while the CV still runs two projects
    # together. Compare against what the PARSER returned: any other ATS reads
    # the file, not our repair, so the user still needs to know.
    headers, returned = projects_listed_vs_returned(data)
    if headers > returned:
        signals.append(
            parse_finding(
                "projects-merged",
                "projects",
                "error",
                f"{headers} projects read as {returned}",
                f"Your projects section lists {headers} projects, and the "
                f"software found {returned}. They're separated in the "
                "preview, but the CV itself runs them together.",
            )
        )
    for i, project in enumerate(parsed.projects):
        path = f"projects[{i}]"
        has_content = bool(project.description or project.bullets)
        if has_content and not project.name:
            signals.append(
                parse_finding(
                    "project-missing-name",
                    f"{path}.name",
                    "warning",
                    None,
                    f"Project {i + 1} has text but we couldn't find its name.",
                    per_item=True,
                )
            )
        if headers <= returned and (alien := _foreign_links(project)):
            label = project.name or f"project {i + 1}"
            signals.append(
                parse_finding(
                    "projects-merged",
                    path,
                    "error",
                    alien[0],
                    f"The entry for {label} also links to {alien[0]}, which "
                    "suggests two projects were read as one.",
                    per_item=True,
                )
            )
    return signals


def _document_signals(doc: dict[str, Any]) -> list[Finding]:
    """Document-level parse risks. A scanned CV is the biggest one: the text
    only exists because OCR recovered it, and many ATS won't even try."""
    if (doc.get("meta") or {}).get("isOcrd") is True:
        return [
            parse_finding(
                "scanned-document",
                "document",
                "warning",
                "scanned document (OCR)",
                "This CV is a scanned image, so the software had to guess the letters.",
            )
        ]
    return []


def _misread_letter_signals(doc: dict[str, Any]) -> list[Finding]:
    """Words whose letters the PDF's own font maps wrong. We read them right
    (app.parsing.letters), but other software won't, so the user hears
    about each one."""
    words = (doc.get("meta") or {}).get("misreadWords") or {}
    return [
        parse_finding(
            "misread-letters",
            "document",
            "error",
            right,
            f'Software reads "{wrong}" where your CV shows "{right}".',
        )
        for wrong, right in words.items()
    ]


def detect_signals(doc: dict[str, Any], parsed: ParseResponse) -> list[Finding]:
    data = doc.get("data") or {}
    signals = (
        _document_signals(doc)
        + _misread_letter_signals(doc)
        + _contact_signals(parsed)
        + _work_signals(parsed)
        + _misread_bullet_signals(parsed)
        + _education_signals(parsed)
        + _project_signals(data, parsed)
        + _duplicate_signals(parsed)
    )
    return sorted(signals, key=lambda s: _SEVERITY_ORDER[s.severity])

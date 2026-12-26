"""Mis-parse detection: inspect the raw Affinda output and flag fields that
were likely read wrong.

Confidence metadata comes first (Affinda tells us when it's unsure), then
heuristics for the failure modes that confidence misses — swapped fields,
missing essentials, and skill normalizations that landed in the wrong domain
(e.g. "GCP" read as "Good Clinical Practices").

Messages are user-facing: plain, precise, non-alarming.
"""

import re
from typing import Any

from app.models import Finding, ParseResponse, Project, Severity
from app.rules import fix_hint
from app.services.mapper import projects_listed_vs_returned
from app.services.text_match import URL_PATTERN, URL_TRAILING

LOW_CONFIDENCE = 0.75

# Fields worth a low-confidence flag. Inferred enums (workExperienceType,
# educationLevel) are Affinda's own guesses, not CV content — skip those.
_CONFIDENCE_CHECKED_FIELDS = {
    "workExperienceJobTitle": "title",
    "workExperienceOrganization": "employer",
    "workExperienceDates": "dates",
    "educationOrganization": "institution",
    "educationAccreditation": "degree",
    "educationMajor": "field_of_study",
    "educationDates": "dates",
    "projectTitle": "name",
}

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
    why: str,
    *,
    per_item: bool = False,
    confidence: float | None = None,
) -> Finding:
    return Finding(
        rule=rule,
        fix_hint=fix_hint(rule),
        field_path=field_path,
        severity=severity,
        detected_value=str(detected) if detected is not None else "(empty)",
        message=message,
        why_it_matters=why,
        affects_single_item=per_item,
        confidence=confidence,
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
                "Hiring software files your application under your name. Without "
                "one, your CV may not be linked to you at all.",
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
                "Without an email nobody can contact you, and many hiring "
                "systems quietly drop the application.",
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
                "Recruiters expect one, and some hiring systems treat a profile "
                "without one as incomplete.",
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
                "Recruiters often search by location. Without one, you may not "
                "show up in searches for local jobs.",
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
                    "If your title is filed as a company, recruiters searching for "
                    "that title won't find this job.",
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
                    "Recruiters search by job title. A company name in that spot "
                    "means this job won't show up.",
                    per_item=True,
                )
            )
        if not job.start_date and not job.end_date:
            signals.append(
                parse_finding(
                    "missing-role-dates",
                    f"{path}.dates",
                    "warning",
                    None,
                    f"We couldn't find dates for {label}.",
                    "Hiring software ranks recent experience higher. Jobs with no "
                    "dates are often left out when it adds up your experience.",
                    per_item=True,
                )
            )
        if not job.bullets:
            signals.append(
                parse_finding(
                    "empty-role",
                    f"{path}.bullets",
                    "warning",
                    None,
                    f"We couldn't find any bullet points for {label}.",
                    "Nothing you did in this job can be found when a recruiter searches.",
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
                    "Broken bullets lose the words they were meant to carry.",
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
                    "Hiring software lists it under your education as if it were a degree.",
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
                    "Some hiring systems treat education with no dates as incomplete.",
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
                    'Degree filters (e.g. "BS/MS in CS") will pass over this entry.',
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
                    "The same entry twice makes the CV look broken, and some "
                    "hiring systems count it twice.",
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
                    "The same entry twice makes the CV look broken, and some "
                    "hiring systems count it twice.",
                    per_item=True,
                )
            )
        else:
            seen_work.add(work_key)

    return signals


def _iter_entry_annotations(data: dict[str, Any]) -> list[tuple[str, str, dict]]:
    """Yield (field_path, our_field_name, annotation) for entry sub-fields."""
    out = []
    for key, path_prefix in (
        ("workExperience", "work_experience"),
        ("education", "education"),
        ("project", "projects"),
    ):
        entries = data.get(key)
        if not isinstance(entries, list):
            continue
        for i, entry in enumerate(entries):
            parsed = entry.get("parsed") if isinstance(entry, dict) else None
            if not isinstance(parsed, dict):
                continue
            for affinda_field, our_field in _CONFIDENCE_CHECKED_FIELDS.items():
                annotations = parsed.get(affinda_field)
                if isinstance(annotations, dict):
                    annotations = [annotations]
                if not isinstance(annotations, list):
                    continue
                for ann in annotations:
                    if isinstance(ann, dict):
                        out.append((f"{path_prefix}[{i}].{our_field}", our_field, ann))
    return out


def _confidence_signals(data: dict[str, Any]) -> list[Finding]:
    signals = []
    for field_path, _field, ann in _iter_entry_annotations(data):
        confidence = ann.get("confidence")
        raw = ann.get("raw")
        if isinstance(confidence, (int, float)) and confidence < LOW_CONFIDENCE:
            signals.append(
                parse_finding(
                    "low-confidence-field",
                    field_path,
                    "warning",
                    raw,
                    f'The software read "{raw}" here but was only '
                    f"{int(confidence * 100)}% confident.",
                    "Parts the software isn't sure about are the ones hiring "
                    "systems most often get wrong. Check it against your CV.",
                    per_item=True,
                    confidence=float(confidence),
                )
            )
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
                "Other hiring software reading this file will merge them too, "
                "filing one project's work under the other's name.",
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
                    "Nothing ties these lines to a project, so a reader can't "
                    "tell what they describe.",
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
                    "The second project's heading is gone, so its work is "
                    "filed under the wrong name or lost entirely.",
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
                "Guessing letters from a picture goes wrong far more often than "
                "reading real text, and some hiring systems reject scanned CVs. "
                "Save a PDF straight from your document instead.",
            )
        ]
    return []


def detect_signals(doc: dict[str, Any], parsed: ParseResponse) -> list[Finding]:
    data = doc.get("data") or {}
    signals = (
        _document_signals(doc)
        + _contact_signals(parsed)
        + _work_signals(parsed)
        + _education_signals(parsed)
        + _project_signals(data, parsed)
        + _duplicate_signals(parsed)
        + _confidence_signals(data)
    )
    return sorted(signals, key=lambda s: _SEVERITY_ORDER[s.severity])

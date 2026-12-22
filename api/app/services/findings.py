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
from app.services.text_match import (
    URL_PATTERN,
    URL_TRAILING,
    is_acronym_of,
    tokens,
    tokens_overlap,
)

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

# Skill categories that don't belong on a software CV. A tech term normalized
# into one of these (GCP -> "Good Clinical Practices", Health Care;
# Lovable -> "Water Supply", Energy and Utilities) is a strong mis-read
# signal. Grown from live misfires only — never speculatively.
SUSPECT_SKILL_CATEGORIES = {"Health Care", "Administration", "Energy and Utilities"}

# "Excel" -> "Microsoft Excel" is a correct read even though the category is
# Administration: the extra word is just the vendor. Suppress when the only
# words the normalization added are these.
_VENDOR_WORDS = {
    "microsoft",
    "adobe",
    "google",
    "amazon",
    "apache",
    "oracle",
    "ibm",
    "meta",
}

# Correct normalizations our token heuristics can't see (curated from the
# corpus as we find them).
_KNOWN_GOOD_READS = {
    ("es6", "ecmascript 2015"),
}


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
                "No name was extracted.",
                "The ATS files your application under your name; without one, "
                "your CV may not be linked to you at all.",
            )
        )
    if not contact.email:
        signals.append(
            parse_finding(
                "missing-email",
                "contact.email",
                "error",
                None,
                "No email address was extracted.",
                "Without an email the ATS has no way to contact you. Many "
                "systems silently drop such applications.",
            )
        )
    if not contact.phone:
        signals.append(
            parse_finding(
                "missing-phone",
                "contact.phone",
                "warning",
                None,
                "No phone number was extracted.",
                "Recruiters expect one; some ATS filters treat a missing phone "
                "as an incomplete profile.",
            )
        )
    if not contact.location:
        signals.append(
            parse_finding(
                "missing-location",
                "contact.location",
                "info",
                None,
                "No location was extracted.",
                "Recruiter searches often filter by location; without one you "
                "may not appear in local-role searches.",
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
                    "If the ATS files your title as a company, your role won't "
                    "surface in recruiter searches for that title.",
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
                    f'"{job.title}" was extracted as your job title, but it '
                    "looks like a company name.",
                    "Recruiters search by title; a company name in that field "
                    "means the role won't match.",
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
                    f"No dates were extracted for {label}.",
                    "ATS ranking usually weights recency; undated roles are "
                    "often ignored in experience calculations.",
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
                    f"No bullet points were extracted for {label}.",
                    "Everything you did in this role is invisible to keyword matching.",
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
                    "it may have been split mid-line.",
                    "Fragmented bullets lose the keywords they were meant to carry.",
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
                    "An ATS lists it under your education as if it were a degree.",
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
                    f"No dates were extracted for {label}.",
                    "Some ATS treat undated education as incomplete and rank it lower.",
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
                    f"No degree or field of study was extracted for {label}.",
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
                    "parser split a single entry in two.",
                    "Duplicated entries make the CV look corrupted to a "
                    "reviewer and can double-count in ATS screening.",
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
                    "one, or the parser split a single entry in two.",
                    "Duplicated entries make the CV look corrupted to a "
                    "reviewer and can double-count in ATS screening.",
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
                    f'The parser read "{raw}" here but was only '
                    f"{int(confidence * 100)}% confident.",
                    "Low-confidence fields are the ones ATSs most often get "
                    "wrong. Check this against what your CV actually says.",
                    per_item=True,
                    confidence=float(confidence),
                )
            )
    return signals


def _skill_signals(data: dict[str, Any]) -> list[Finding]:
    signals = []
    seen: set[str] = set()
    skills = data.get("skill")
    if not isinstance(skills, list):
        return []
    for i, ann in enumerate(skills):
        if not isinstance(ann, dict):
            continue
        raw = ann.get("raw")
        parsed = ann.get("parsed")
        if not isinstance(raw, str) or not isinstance(parsed, dict):
            continue
        name = parsed.get("name")
        if not isinstance(name, str) or name.lower() in seen:
            continue

        category = parsed.get("category")
        source_section = (parsed.get("source") or {}).get("section")
        # Skills without a source come from the CV's dedicated skills section
        # — the ones the candidate explicitly listed.
        explicitly_listed = source_section is None

        # Generic lowercase prose fragments ("data", "user", "large") aren't
        # skills the candidate claimed — Affinda inventing a skill from them
        # is noise, not a mis-parse worth showing. Real tech terms carry a
        # capital, digit, or symbol (PyTorch, LLMs, C++, k8s).
        if not explicitly_listed and not re.search(r"[A-Z0-9+#]", raw):
            continue

        raw_tokens, name_tokens = tokens(raw), tokens(name)
        cross_domain = category in SUSPECT_SKILL_CATEGORIES
        renamed = not tokens_overlap(raw_tokens, name_tokens)
        # A clean acronym expansion (AWS -> Amazon Web Services) is a correct
        # read — unless it landed in the wrong domain (GCP -> Good Clinical
        # Practices), which the cross_domain check still catches.
        if renamed and is_acronym_of(raw, name) and not cross_domain:
            continue
        # Corpus-curated correct reads (e.g. ES6 -> ECMAScript 2015).
        if any(t in raw_tokens for t, n in _KNOWN_GOOD_READS if n == name.lower()):
            continue
        # Not renamed and the normalization only added vendor words
        # (Excel -> Microsoft Excel): a correct read, whatever the category.
        if not renamed and cross_domain:
            added = {t for t in name_tokens if not tokens_overlap({t}, raw_tokens)}
            if added <= _VENDOR_WORDS:
                continue

        if cross_domain or renamed:
            seen.add(name.lower())
            # A skill the candidate explicitly listed being misread is a
            # factual error, as is a replaced term landing in the wrong
            # domain. Oddities inferred from prose stay quiet notes.
            severity: Severity = (
                "error" if explicitly_listed or (renamed and cross_domain) else "info"
            )
            why = (
                "Keyword matching runs on the normalized skill, not your "
                "words. Recruiters searching for what you actually wrote "
                "won't find this."
            )
            if isinstance(category, str) and cross_domain:
                article = "an" if category[0].lower() in "aeiou" else "a"
                message = (
                    f'"{raw.strip()}" was read as "{name}", {article} '
                    f"{category} skill, which doesn't belong on a software CV."
                )
            else:
                message = f'"{raw.strip()}" was read as "{name}".'
            signals.append(
                parse_finding(
                    "skill-misread",
                    f"skills[{i}]",
                    severity,
                    name,
                    message,
                    why,
                    per_item=True,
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
                f"parser returned {returned}. They're separated in the "
                "preview, but the CV itself runs them together.",
                "Another ATS reading this file will merge them the same way, "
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
                    f"Project {i + 1} has content but no name was extracted.",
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
                "This CV is a scanned image. The text had to be recovered by OCR.",
                "OCR extraction is far less reliable than reading real text, "
                "and some ATS reject scanned CVs outright. Export a text-based "
                "PDF instead.",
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
        + _skill_signals(data)
    )
    return sorted(signals, key=lambda s: _SEVERITY_ORDER[s.severity])

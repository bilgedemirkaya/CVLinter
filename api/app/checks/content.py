"""Content lint: code-review-style findings about the CV's substance.

Content-lane rules for the shared Finding engine — same type, same rendering
pipeline, same telemetry path as parse signals, and never touching the parse
score (enforced in score.py). Aggregated in the UI as a findings tally, the
ESLint model — never a quality grade; see docs/history.md Phase 2 for why.

Severity in this lane: "warning" renders as "to fix", "info" as "to
consider". "error" is reserved for the parse lane — nothing about writing
style is an error.

The word lists are placeholders for the recruiter co-founder to own.
"""

import re
from typing import Any

from pydantic import BaseModel

from app.checks.spelling import misspellings
from app.checks.text_match import (
    is_acronym_of,
    tokens,
    tokens_overlap,
    without_bold,
)
from app.models import (
    SECTION_HEADING_MARKERS,
    Finding,
    ParseResponse,
    QuickFix,
    Severity,
    heading_spans,
)
from app.rules import fix_hint

# --- knobs (published on /guide) ---------------------------------------------

WEAK_OPENERS = (
    "responsible for",
    "worked on",
    "worked with",
    "helped",
    "assisted",
    "participated in",
    "involved in",
    "tasked with",
    "duties included",
)

# Summary self-descriptions that say nothing verifiable — placeholder list,
# the recruiter co-founder's to own like the other word lists.
SUMMARY_BUZZWORDS = (
    "results-driven",
    "results driven",
    "passionate",
    "team player",
    "detail-oriented",
    "detail oriented",
    "self-starter",
    "go-getter",
    "dynamic",
    "synergy",
    "hard-working",
    "hardworking",
    "think outside the box",
    "proven track record",
)
LONG_SUMMARY_WORDS = 70

LONG_BULLET_WORDS = 45
FRAGMENT_MAX_WORDS = 4
SKILL_LIST_CAP = 8  # aggregate findings name at most this many skills

# Skill categories that don't belong on a software CV. A tech term Affinda
# filed under one of these (GCP -> "Good Clinical Practices", Health Care)
# is its taxonomy misfiring, not a skill the candidate claimed.
SUSPECT_SKILL_CATEGORIES = {"Health Care", "Administration", "Energy and Utilities"}

# Words the parser files as skills that are concepts or file formats, not
# tools anyone lists. Grown from the corpus only.
_NOT_A_TOOL = {
    "api",
    "apis",
    "framework",
    "frameworks",
    "pdf",
    # where people post, not what they build with
    "github",
    "gitlab",
    "linkedin",
    "kaggle",
    "medium",
    "stack overflow",
    "youtube",
}

HAS_METRIC = re.compile(r"\d|%|\$")
_FIRST_PERSON = re.compile(r"\b(I|my|My)\b")


def content_finding(
    rule: str,
    field_path: str,
    severity: Severity,
    detected: Any,
    message: str,
    why: str,
    *,
    per_item: bool = True,
    quick_fix: QuickFix | None = None,
) -> Finding:
    return Finding(
        lane="content",
        rule=rule,
        fix_hint=fix_hint(rule),
        field_path=field_path,
        severity=severity,
        detected_value=str(detected) if detected is not None else "(empty)",
        message=message,
        why_it_matters=why,
        affects_single_item=per_item,
        quick_fix=quick_fix,
    )


def _matching_case(word: str, suggestion: str) -> str:
    """ "Sofware" -> "Software", "SOFWARE" -> "SOFTWARE"."""
    if word.isupper() and len(word) > 1:
        return suggestion.upper()
    if word[0].isupper():
        return suggestion[0].upper() + suggestion[1:]
    return suggestion


def typo_quick_fix(word: str, suggestion: str) -> QuickFix:
    return QuickFix(find=word, replace=_matching_case(word, suggestion))


_LEADING_I = re.compile(r"I\s+(\S)")


def drop_leading_i(text: str) -> QuickFix | None:
    """ "I designed the API" -> "Designed the API", but only when that "I"
    is the line's only first person: dropping it must clear the problem."""
    match = _LEADING_I.match(text)
    if not match or len(_FIRST_PERSON.findall(text)) != 1:
        return None
    return QuickFix(find=match.group(0), replace=match.group(1).upper())


_SENTENCE_I = re.compile(r"(^|[.!?]\s+)(?:I am|I'm|I've|I have|I)\s+(\w)")


def drop_sentence_i(text: str) -> QuickFix | None:
    """For a summary: drop "I", "I'm", "I am", "I've", "I have" where a
    sentence starts, and only when that leaves no first person behind."""
    fixed = _SENTENCE_I.sub(lambda m: m.group(1) + m.group(2).upper(), text)
    if fixed == text or _FIRST_PERSON.search(fixed):
        return None
    return QuickFix(find=text, replace=fixed)


class LineHit(BaseModel):
    """One deterministic rule firing on a single line of text."""

    rule: str
    severity: str
    message: str


class LineLint(BaseModel):
    """POST /lint/line response: the same deterministic bullet rules the
    report runs, on one line, so an inline rewrite gets re-evaluated the
    moment it's saved."""

    hits: list[LineHit]
    has_metric: bool


def lint_line(text: str) -> LineLint:
    """The per-bullet deterministic rules, phrased line-local (no role
    label: the caller is looking at the line). Same constants as the
    report's rules; a rewrite that clears a rule here clears it there."""
    # the editor's bold markers are formatting, not words: a bolded opener
    # is still an opener
    line = " ".join(without_bold(text).split())
    hits: list[LineHit] = []
    lowered = line.lower()
    opener = next((w for w in WEAK_OPENERS if lowered.startswith(w)), None)
    if opener:
        hits.append(
            LineHit(
                rule="weak-opener",
                severity="warning",
                message=f'Opens with "{opener}". That describes a duty, not a result.',
            )
        )
    words = len(line.split())
    if words > LONG_BULLET_WORDS:
        hits.append(
            LineHit(
                rule="long-bullet",
                severity="info",
                message=f"Runs {words} words. Think about splitting it.",
            )
        )
    elif words <= FRAGMENT_MAX_WORDS and len(line) >= 20:
        hits.append(
            LineHit(
                rule="fragment-bullet",
                severity="info",
                message="Not a full sentence. It uses up a line without saying what you did.",
            )
        )
    if _FIRST_PERSON.search(line):
        hits.append(
            LineHit(
                rule="first-person",
                severity="info",
                message='Uses "I". CVs leave it out by convention.',
            )
        )
    hits.extend(
        LineHit(rule="typo", severity="warning", message=_typo_message(word, fix))
        for word, fix in misspellings(line)
    )
    return LineLint(hits=hits, has_metric=bool(HAS_METRIC.search(line)))


# --- bullet rules -------------------------------------------------------------


def _bullet_findings(parsed: ParseResponse) -> list[Finding]:
    findings = []
    for i, job in enumerate(parsed.work_experience):
        label = job.employer or job.title or f"role {i + 1}"
        path = f"work_experience[{i}].bullets"
        if job.is_open_source_credit:
            continue

        for bullet in job.bullets:
            lowered = bullet.lower()
            opener = next((w for w in WEAK_OPENERS if lowered.startswith(w)), None)
            if opener:
                findings.append(
                    content_finding(
                        "weak-opener",
                        path,
                        "warning",
                        bullet[:60],
                        f'A bullet under {label} opens with "{opener}". That '
                        "describes a duty, not a result.",
                        "Recruiters skim for results. Opening with a duty hides "
                        "yours behind filler.",
                    )
                )

            words = len(bullet.split())
            if words > LONG_BULLET_WORDS:
                findings.append(
                    content_finding(
                        "long-bullet",
                        path,
                        "info",
                        bullet[:60],
                        f"A bullet under {label} runs {words} words. "
                        "Think about splitting it.",
                        "Past a couple of lines, people stop reading a bullet.",
                    )
                )
            # short-but-not-mangled: the parse lane owns <20-char fragments
            elif words <= FRAGMENT_MAX_WORDS and len(bullet) >= 20:
                findings.append(
                    content_finding(
                        "fragment-bullet",
                        path,
                        "info",
                        bullet,
                        f'"{bullet}" under {label} isn\'t a full sentence.',
                        "It uses up a line without saying what you did.",
                    )
                )

            if _FIRST_PERSON.search(bullet):
                findings.append(
                    content_finding(
                        "first-person",
                        path,
                        "info",
                        bullet[:60],
                        f'A bullet under {label} uses "I" or "my".',
                        'CVs leave out "I" by convention. Writing it reads as unedited.',
                        quick_fix=drop_leading_i(bullet),
                    )
                )

    return findings


# --- spelling -----------------------------------------------------------------


def _typo_message(word: str, suggestion: str) -> str:
    return f'"{word}" looks misspelled. Did you mean "{suggestion}"?'


def _prose(parsed: ParseResponse) -> list[tuple[str, str]]:
    """(field path, text) for everything the candidate wrote in sentences or
    short phrases. Names (employers, schools, projects) are left out: a
    dictionary can't judge a name."""
    texts = [("summary", parsed.summary or "")]
    for i, job in enumerate(parsed.work_experience):
        texts.append((f"work_experience[{i}].title", job.title or ""))
        texts += [(f"work_experience[{i}].bullets", b) for b in job.bullets]
    for i, edu in enumerate(parsed.education):
        if not edu.is_fragment():
            line = edu.line or " ".join(filter(None, (edu.degree, edu.field_of_study)))
            texts.append((f"education[{i}]", line))
    for i, project in enumerate(parsed.projects):
        texts.append((f"projects[{i}].description", project.description or ""))
        texts += [(f"projects[{i}].bullets", b) for b in project.bullets]
    return texts


def _typo_findings(parsed: ParseResponse) -> list[Finding]:
    """One finding per misspelled word, anchored on the word itself: the
    preview marks the first line that contains it."""
    # a word the candidate lists as a skill is vouched for, however odd
    known = frozenset(w.lower() for skill in parsed.skills_flat for w in skill.split())
    findings: dict[str, Finding] = {}
    for path, text in _prose(parsed):
        for word, suggestion in misspellings(text, known):
            if word in findings:
                continue
            findings[word] = content_finding(
                "typo",
                path,
                "warning",
                word,
                _typo_message(word, suggestion),
                "A careful reader notices a typo first, and it reads as a CV "
                "nobody proofread.",
                quick_fix=typo_quick_fix(word, suggestion),
            )
    return list(findings.values())


# --- summary rules ------------------------------------------------------------


def _summary_findings(parsed: ParseResponse) -> list[Finding]:
    summary = (parsed.summary or "").strip()
    if not summary:
        return []
    findings = []
    lowered = summary.lower()

    hits = [b for b in SUMMARY_BUZZWORDS if b in lowered]
    if hits:
        shown = ", ".join(f'"{h}"' for h in dict.fromkeys(hits))
        findings.append(
            content_finding(
                "summary-buzzword",
                "summary",
                "warning",
                summary[:60],
                f"Your summary leans on {shown}, words a recruiter can't check.",
                "Your summary is the most-read part of your CV. Generic "
                "adjectives use it up without saying anything.",
            )
        )

    words = len(summary.split())
    if words > LONG_SUMMARY_WORDS:
        findings.append(
            content_finding(
                "summary-length",
                "summary",
                "info",
                summary[:60],
                f"Your summary runs {words} words. Two or three short "
                "sentences is the norm.",
                "Recruiters give the summary a few seconds. Past a short "
                "paragraph, they stop reading.",
            )
        )

    if _FIRST_PERSON.search(summary):
        findings.append(
            content_finding(
                "first-person",
                "summary",
                "info",
                summary[:60],
                'Your summary uses "I" or "my".',
                'CVs leave out "I" by convention. Writing it reads as unedited.',
                quick_fix=drop_sentence_i(summary),
            )
        )
    return findings


# --- skills coherence ---------------------------------------------------------


def _skill_annotations(doc: dict[str, Any]) -> list[dict[str, Any]]:
    skills = (doc.get("data") or {}).get("skill")
    return (
        [s for s in skills if isinstance(s, dict)] if isinstance(skills, list) else []
    )


def _evidence_text(parsed: ParseResponse) -> str:
    parts = [parsed.summary or ""]
    for job in parsed.work_experience:
        parts.extend(job.bullets)
    for project in parsed.projects:
        parts.append(project.description or "")
        parts.extend(project.bullets)
    return " ".join(parts).lower()


# Headings that end a skills section when slicing raw text: the sections that
# conventionally follow it. A category label inside the skills block
# ("Languages: Go, Python") is excluded by the colon, not by its case.
_SKILLS_SECTION_END_MARKERS = (
    SECTION_HEADING_MARKERS["experience"]
    + SECTION_HEADING_MARKERS["education"]
    + (
        "PROJECTS",
        "CERTIFICATIONS",
        "PUBLICATIONS",
        "AWARDS",
        "LANGUAGES",
        "REFERENCES",
    )
)


def _skills_section_span(doc: dict[str, Any]) -> tuple[str, int, int, int] | None:
    """(raw text, heading start, body start, end) of the skills section."""
    raw_text = (doc.get("data") or {}).get("rawText")
    if not isinstance(raw_text, str):
        return None
    starts = heading_spans(raw_text, SECTION_HEADING_MARKERS["skills"])
    if not starts:
        return None
    start, body = starts[0]
    ends = [
        s
        for s, _ in heading_spans(
            raw_text, _SKILLS_SECTION_END_MARKERS, allow_colon=False
        )
        if s >= body
    ]
    return raw_text, start, body, min(ends) if ends else len(raw_text)


def skills_section_text(doc: dict[str, Any]) -> str | None:
    """The raw-text slice of the CV's skills section, or None if no heading.

    This is the ground truth for "the candidate listed it": Affinda dedupes
    skills, so one mentioned in both a bullet and the skills section gets a
    single annotation whose source points at the bullet — source alone can't
    say what the skills section contains, but the extracted text can.
    """
    span = _skills_section_span(doc)
    if span is None:
        return None
    raw_text, start, _, end = span
    return raw_text[start:end]


def skills_section_items(doc: dict[str, Any]) -> list[str]:
    """The candidate's own skills entries, as written, heading excluded:
    "Languages: Python", "Go", "Docker". Empty when they wrote no skills
    section; skills the parser inferred from prose never count as listed."""
    span = _skills_section_span(doc)
    if span is None:
        return []
    raw_text, _, body, end = span
    items = re.split(r"[\n,;|•·]+", raw_text[body:end])
    return [item.strip(" :-\t") for item in items if 1 < len(item.strip(" :-\t")) <= 80]


def has_own_skills_section(doc: dict[str, Any]) -> bool:
    """Did the candidate write a skills section, as opposed to Affinda
    inferring skills from their prose?

    The ground truth for anything that treats the skills section as real:
    the export renders from it, the coherence rules compare against it, and
    the parse score decides whether the section exists at all. A slice that
    is only the heading counts as nothing: the heading is there, the content
    isn't, which is a parse failure rather than a missing section.
    """
    slice_ = skills_section_text(doc)
    if not slice_:
        return False
    spans = heading_spans(slice_, SECTION_HEADING_MARKERS["skills"])
    body = slice_[spans[0][1] :] if spans else slice_
    return bool(body.strip(" :\n\t"))


def _term_in_text(term: str, text: str) -> bool:
    # whole-term match ("Java" must not match inside "JavaScript"), tolerant
    # of line breaks inside multi-word terms
    pattern = re.escape(term).replace(r"\ ", r"\s+")
    return bool(
        re.search(rf"(?<![A-Za-z0-9]){pattern}(?![A-Za-z0-9])", text, re.IGNORECASE)
    )


def _skills_coherence(doc: dict[str, Any], parsed: ParseResponse) -> list[Finding]:
    # Without a skills heading there's no ground truth for "explicitly
    # listed" — comparing bullets against it would fabricate a "not in your
    # skills section" claim about a section that doesn't exist. Confirmed
    # live: a CV with no skills section at all still produced over a
    # hundred Affinda skill tags pulled from plain prose (job titles,
    # generic nouns like "architecture"), which a source-based proxy
    # mistook for an explicit list.
    skills_text = skills_section_text(doc)
    if skills_text is None:
        return []

    findings = []
    annotations = _skill_annotations(doc)

    def listed(term: str) -> bool:
        return _term_in_text(term, skills_text)

    explicit_raws = [
        clean
        for ann in annotations
        if isinstance(ann.get("raw"), str)
        and len(clean := ann["raw"].strip(" ,.;()")) >= 2
        and listed(clean)
    ]

    # Listed but never evidenced: what the candidate wrote in the skills
    # section that no bullet, summary, or project ever demonstrates.
    evidence = _evidence_text(parsed)
    unevidenced = [
        raw
        for raw in dict.fromkeys(explicit_raws)  # dedupe, keep order
        if len(raw) >= 2 and raw.lower() not in evidence
    ]
    if unevidenced:
        shown = ", ".join(unevidenced[:SKILL_LIST_CAP])
        more = len(unevidenced) - SKILL_LIST_CAP
        findings.append(
            content_finding(
                "skill-unevidenced",
                "skills",
                "info",
                shown,
                f"Listed in skills but not shown in any bullet: {shown}"
                + (f" (+{more} more)" if more > 0 else "")
                + ".",
                "A recruiter can't trust a skill no job or project shows. The "
                "best skills sections are backed up by your bullets.",
                per_item=False,
            )
        )

    # Evidenced but not listed: software the parser found in prose that the
    # skills section never mentions. Reported in the candidate's own words —
    # normalized names can be parser inventions (raw "engine," became
    # "UNIGINE Engine"), and we never advise adding those.
    explicit_token_sets = [tokens(raw) for raw in explicit_raws]
    unlisted = []
    seen_unlisted: set[str] = set()
    for ann in annotations:
        parsed_skill = ann.get("parsed") or {}
        if parsed_skill.get("isSoftware") is not True:
            continue
        raw = ann.get("raw")
        name = parsed_skill.get("name")
        if not isinstance(raw, str) or not isinstance(name, str):
            continue
        raw_clean = raw.strip(" ,.;()")
        if len(raw_clean) < 2 or raw_clean.lower() in seen_unlisted:
            continue
        # lowercase prose fragments aren't skills the candidate claimed;
        # real tech terms carry a capital, digit, or symbol
        if not re.search(r"[A-Z0-9+#]", raw_clean):
            continue
        # A rename beyond an acronym expansion, or one landed cross-domain, is
        # the parser's taxonomy talking, no basis for advice. So are "common
        # skills" ("Google" in "integrated Google APIs") and generic concepts
        # no one lists as a tool: both told candidates to add words to their
        # skills section that don't belong there.
        if parsed_skill.get("category") in SUSPECT_SKILL_CATEGORIES:
            continue
        if parsed_skill.get("type") == "Common Skill":
            continue
        if raw_clean.lower() in _NOT_A_TOOL:
            continue
        # a run of words ("AI chatbot", "Intel Math Kernel Library") or a
        # list ("REST, RESTful") is a phrase from a sentence, not one tool
        words = raw_clean.split()
        if "," in raw_clean or len(words) > 3:
            continue
        if len(words) > 1 and any(w.islower() for w in words):
            continue
        raw_tokens, name_tokens = tokens(raw_clean), tokens(name)
        if not tokens_overlap(raw_tokens, name_tokens) and not is_acronym_of(
            raw_clean, name
        ):
            continue
        if listed(raw_clean) or listed(name):
            continue
        if any(
            tokens_overlap(raw_tokens | name_tokens, ts) for ts in explicit_token_sets
        ):
            continue
        seen_unlisted.add(raw_clean.lower())
        unlisted.append(raw_clean)
    if explicit_raws and unlisted:
        shown = ", ".join(unlisted[:SKILL_LIST_CAP])
        findings.append(
            content_finding(
                "skill-unlisted",
                "skills",
                "info",
                shown,
                f"In your bullets but not your skills section: {shown}.",
                "Recruiters usually search the skills section, so a tool "
                "that only appears in a sentence can be missed.",
                per_item=False,
            )
        )
    return findings


# --- format rules -------------------------------------------------------------


def _format_findings(doc: dict[str, Any]) -> list[Finding]:
    findings = []
    if _looks_two_column(doc):
        findings.append(
            content_finding(
                "two-column",
                "document",
                "info",
                "two-column layout",
                "Your CV appears to use a two-column layout.",
                "Some hiring software reads two columns fine and some mixes "
                "them up. One column is the safe choice.",
                per_item=False,
            )
        )
    return findings


def _looks_two_column(doc: dict[str, Any]) -> bool:
    """From the PDF's own layout when we read it (app.parsing.layout). A
    Word file has none, so there: Affinda's entries starting in two distinct
    x-bands. Conservative: single-column CVs anchor every entry at the left
    margin."""
    data = doc.get("data") or {}
    meta = doc.get("meta") or {}
    columns = meta.get("columns")
    if isinstance(columns, list) and columns:
        return any(isinstance(n, int) and n >= 2 for n in columns)
    pages = meta.get("pages")
    if not isinstance(pages, list) or not pages:
        return False
    width = pages[0].get("width")
    if not isinstance(width, (int, float)) or width <= 0:
        return False

    x_fractions = []
    for key in ("workExperience", "education", "project"):
        for entry in data.get(key) or []:
            rect = entry.get("rectangle") if isinstance(entry, dict) else None
            if isinstance(rect, dict) and isinstance(rect.get("x0"), (int, float)):
                x_fractions.append(rect["x0"] / width)

    if len(x_fractions) < 4:
        return False
    left = sum(1 for x in x_fractions if x < 0.20)
    right = sum(1 for x in x_fractions if x > 0.45)
    return left >= 2 and right >= 2


_SEVERITY_ORDER = {"warning": 0, "info": 1}


def detect_content(doc: dict[str, Any], parsed: ParseResponse) -> list[Finding]:
    findings = (
        _bullet_findings(parsed)
        + _typo_findings(parsed)
        + _summary_findings(parsed)
        + _skills_coherence(doc, parsed)
        + _format_findings(doc)
    )
    return sorted(findings, key=lambda f: _SEVERITY_ORDER[f.severity])

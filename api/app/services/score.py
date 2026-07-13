"""The parse score: how well a CV survives ATS extraction.

Scores *parseability*, not CV quality. The score is a transparent roll-up of
the parse signals the user already sees, with two refinements over naive
signal-counting:

  1. A signal's damage scales with how much of its section it affects —
     one undated role out of five hurts less than five out of five.
  2. Damage within a section compounds with diminishing returns, so a
     section degrades toward a floor instead of clipping at zero. The score
     stays discriminating even for badly-parsed CVs.

Empty sections are split into two cases: the parser failing to read a
section the CV clearly has (a heavy parse failure) vs. the CV genuinely not
having one (an advisory, never a penalty).

Every constant is published verbatim on /methodology. Change one, bump
METHOD_VERSION, update that page in the same commit.
"""

from app.models import Deduction, ParseResponse, ParseScore, ParseSignal, SectionScore

METHOD_VERSION = "parse-score/v2"

# Base damage per signal, in section-fraction units: an "error" affecting the
# whole section removes 55% of what remains of its score. Chosen, not yet
# derived — provisional until calibrated against the CV corpus.
SEVERITY_BASE = {"error": 0.55, "warning": 0.22, "info": 0.05}

# Confidence-based signals scale by how low the confidence is: a read at the
# flag threshold barely stings, a 40% read hits ~1.35x.
CONFIDENCE_FLAG_THRESHOLD = 0.75

# The parser choking on a section that clearly exists is the worst outcome.
PARSE_FAILURE_DAMAGE = 0.95

# Coverage scaling divides a per-item signal's damage by the section's item
# count, capped here: keyword-search damage is absolute (a recruiter searching
# the one skill that was misread gets zero hits), so a 68-item skills list
# must not dilute a misread to nothing. Provisional, like SEVERITY_BASE.
COVERAGE_CAP = 10

# Relative section weights, renormalized over the sections a CV has.
SECTION_WEIGHTS = {
    "contact": 20,
    "experience": 40,
    "education": 15,
    "skills": 25,
    "projects": 10,
}

# Legitimately optional: absence drops the section from the roll-up.
OPTIONAL_SECTIONS = {"projects"}

# Core sections whose absence needs the parse-failure vs genuinely-absent test.
CORE_CONTENT_SECTIONS = ("experience", "education", "skills")

# Provisional until calibrated against the corpus; /methodology says so.
GRADE_BANDS = [(90, "A"), (75, "B"), (60, "C"), (40, "D"), (0, "F")]

_PREFIX_TO_SECTION = {
    "contact": "contact",
    "work_experience": "experience",
    "education": "education",
    "skills": "skills",
    "projects": "projects",
}


def _grade(score: int) -> str:
    return next(grade for threshold, grade in GRADE_BANDS if score >= threshold)


def _section_of(field_path: str) -> str | None:
    prefix = field_path.split(".")[0].split("[")[0]
    return _PREFIX_TO_SECTION.get(prefix)


def _signal_damage(signal: ParseSignal, section_item_count: int) -> float:
    """Damage in section-fraction units (0.0-1.0), before compounding."""
    damage = SEVERITY_BASE[signal.severity]

    # Low-confidence reads hurt proportionally to how unsure the parser was.
    if signal.confidence is not None:
        shortfall = max(0.0, CONFIDENCE_FLAG_THRESHOLD - signal.confidence)
        damage *= 1.0 + shortfall

    # Coverage scaling: a problem on one item of N is 1/N of a section-wide
    # one, with N capped so long lists don't dilute real damage to nothing.
    if signal.affects_single_item and section_item_count > 1:
        damage /= min(section_item_count, COVERAGE_CAP)

    return min(damage, 1.0)


def _section_score(damages: list[float]) -> int:
    """Compound damages with diminishing returns.

    Each signal removes its fraction of what REMAINS, not of the original
    100: remaining = 100 * product(1 - d). Two whole-section errors leave
    ~20, three leave ~9 — never a hard zero that erases further signal.
    """
    remaining = 1.0
    for damage in damages:
        remaining *= 1.0 - damage
    return round(remaining * 100)


def compute_score(parsed: ParseResponse) -> ParseScore:
    item_counts = {
        "contact": 1,
        "experience": max(1, len(parsed.work_experience)),
        "education": max(1, len(parsed.education)),
        "skills": max(1, len(parsed.skills_flat)),
        "projects": max(1, len(parsed.projects)),
    }
    section_is_empty = {
        "experience": not parsed.work_experience,
        "education": not parsed.education,
        "skills": not parsed.skills_flat,
    }

    damages: dict[str, list[float]] = {s: [] for s in SECTION_WEIGHTS}
    deductions: dict[str, list[Deduction]] = {s: [] for s in SECTION_WEIGHTS}

    for signal in parsed.parse_signals:
        # The score measures parseability only — content-lane findings
        # (Phase 2 lint) never affect it, by construction.
        if signal.lane != "parse":
            continue
        section = _section_of(signal.field_path)
        if section is None:
            continue
        damage = _signal_damage(signal, item_counts[section])
        damages[section].append(damage)
        deductions[section].append(
            Deduction(
                field_path=signal.field_path,
                severity=signal.severity,
                points=round(damage * 100),  # % of the section this removes
                message=signal.message,
            )
        )

    # Empty core sections: parse failure (heading present in the raw text but
    # nothing extracted) vs genuinely absent (no heading either).
    advisories: list[str] = []
    genuinely_absent: set[str] = set()
    for section in CORE_CONTENT_SECTIONS:
        if not section_is_empty[section]:
            continue
        if parsed.raw_text_has_section(section):
            damages[section] = [PARSE_FAILURE_DAMAGE]
            deductions[section] = [
                Deduction(
                    field_path=section,
                    severity="error",
                    points=round(PARSE_FAILURE_DAMAGE * 100),
                    message=(
                        f"Your CV appears to have a {section} section, but the "
                        "parser couldn't extract it. This is the most serious "
                        "parse failure — an ATS likely can't read it either."
                    ),
                )
            ]
        else:
            genuinely_absent.add(section)
            advisories.append(
                f"No {section} section detected. Not counted against your "
                "parse score, but most engineering CVs include one."
            )

    present = [
        s
        for s in SECTION_WEIGHTS
        if not (s in OPTIONAL_SECTIONS and not parsed.projects)
        and s not in genuinely_absent
    ]
    total_weight = sum(SECTION_WEIGHTS[s] for s in present)

    sections: list[SectionScore] = []
    weighted_sum = 0.0
    for name in present:
        score = _section_score(damages[name])
        weight = SECTION_WEIGHTS[name] / total_weight
        weighted_sum += score * weight
        sections.append(
            SectionScore(
                section=name,
                score=score,
                grade=_grade(score),
                weight=round(weight, 4),
                deductions=deductions[name],
            )
        )

    overall = round(weighted_sum)
    return ParseScore(
        overall=overall,
        grade=_grade(overall),
        sections=sections,
        advisories=advisories,
        method_version=METHOD_VERSION,
    )

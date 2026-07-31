"""JD matching (Phase 3): paste a job description, get an honest gap
analysis — which requirements the CV *evidences*, which it merely *mentions*,
and which it can't credibly claim.

This is the one place a content-adjacent number is legitimate ("you evidence
6 of 10 requirements"), because it's anchored to a concrete JD — see ROADMAP.

Design, mirroring the proven llm_lint pattern:

- One structured-output Haiku call per (JD, CV) pair, temperature 0, cached
  by content hash + prompt version.
- The model cites evidence by index into units WE construct; citations are
  validated in code. A requirement only counts as "evidenced" if a cited
  unit is a bullet — a skills-list mention can never be evidence, enforced
  here, not in the prompt.
- Honest by construction: the output schema classifies and cites. There is
  no field for keyword suggestions or rewritten text.

Unlike the lint lane this IS the feature, so failures surface as errors
instead of degrading silently.

Disclosed on /methodology.
"""

import asyncio
import hashlib
import json
import logging
import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from app.models import ParseResponse
from app.services.disk_cache import disk_cache_enabled

logger = logging.getLogger("cvlinter.jd_match")

MODEL = "claude-haiku-4-5-20251001"
MATCH_TIMEOUT_SECONDS = 60.0
PROMPT_VERSION = "jd-match/v2"  # cache key: bump when prompt OR post-processing changes
MAX_REQUIREMENTS = 12
MAX_NOTE_CHARS = 140
MAX_EVIDENCE_CHARS = 300  # per unit, keeps the call bounded on huge CVs

EvidenceKind = Literal["bullet", "skill", "summary"]
MatchStatus = Literal["evidenced", "mentioned", "missing"]


class EvidenceUnit(BaseModel):
    """One citable piece of the CV. `kind` decides what a citation can prove:
    only bullets (real work) can make a requirement "evidenced"."""

    index: int
    kind: EvidenceKind
    where: str  # "Chess.com", "Project — VisProbe", "skills", "summary"
    text: str


class RequirementMatch(BaseModel):
    """The model's output schema: classification and citations only."""

    requirement: str  # the JD requirement, in plain words
    status: MatchStatus
    evidence_indices: list[int]
    note: str  # what was (or wasn't) found — never advice to add keywords


class MatchClassifications(BaseModel):
    requirements: list[RequirementMatch]


class MatchedRequirement(BaseModel):
    """One row of the result, with citations resolved for display."""

    requirement: str
    status: MatchStatus
    evidence: list[EvidenceUnit]
    note: str


class JDMatchResult(BaseModel):
    requirements: list[MatchedRequirement]
    evidenced: int
    mentioned: int
    missing: int
    method_version: str = PROMPT_VERSION


class JDMatchError(Exception):
    """The match couldn't run; the endpoint turns this into an HTTP error."""


SYSTEM_PROMPT = """You are a gap analyst matching a software engineer's CV \
against a job description.

Input: a job description and a numbered list of CV evidence units, each with
a kind — "bullet" (work the candidate did), "skill" (an entry in their skills
list), or "summary".

First extract the concrete requirements of the role: specific technologies,
kinds of experience, and responsibilities the JD asks for. Ignore boilerplate
(equal-opportunity text, benefits, company blurb). Merge duplicates. At most
12 requirements; fewer is better than padded.

Then classify each requirement:

- evidenced: at least one bullet demonstrates the candidate actually doing
  it. Cite the bullet indices. Semantic matches count ("built CI/CD pipeline"
  evidences "deployment automation") — but only when the work genuinely
  demonstrates the requirement, not merely touches the same domain.
- mentioned: it appears only in skills or summary — claimed, never shown.
  Cite those indices.
- missing: nothing in the CV supports it. Cite nothing.

Only use indices that exist in the input. Be strict: a stretch match hurts
the candidate more than an honest gap. The note states what you found in at
most 15 words, plain English, plain punctuation, never an em dash. You classify and cite only — never suggest
wording, keywords, or additions to the CV."""


def jd_match_enabled() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def build_evidence_units(parsed: ParseResponse) -> list[EvidenceUnit]:
    units: list[EvidenceUnit] = []

    def add(kind: EvidenceKind, where: str, text: str) -> None:
        text = text.strip()
        if text:
            units.append(
                EvidenceUnit(
                    index=len(units),
                    kind=kind,
                    where=where,
                    text=text[:MAX_EVIDENCE_CHARS],
                )
            )

    if parsed.summary:
        add("summary", "summary", parsed.summary)
    for job in parsed.work_experience:
        where = job.employer or job.title or "work experience"
        for bullet in job.bullets:
            add("bullet", where, bullet)
    for project in parsed.projects:
        where = f"Project: {project.name}" if project.name else "Projects"
        if project.description:
            add("bullet", where, project.description)
        for bullet in project.bullets:
            add("bullet", where, bullet)
    for skill in parsed.skills_flat:
        add("skill", "skills", skill)
    return units


def _cache_path(jd_text: str, units: list[EvidenceUnit]) -> Path:
    payload = [PROMPT_VERSION, MODEL, jd_text, [u.model_dump() for u in units]]
    key = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    cache_dir = Path(os.environ.get("PARSE_CACHE_DIR", ".cache")) / "jd"
    return cache_dir / f"{key}.json"


def _classify(jd_text: str, units: list[EvidenceUnit]) -> MatchClassifications:
    import anthropic

    client = anthropic.Anthropic()
    user_message = json.dumps(
        {
            "job_description": jd_text,
            "cv_evidence": [u.model_dump() for u in units],
        }
    )
    response = client.messages.parse(
        model=MODEL,
        max_tokens=3000,
        temperature=0,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_message}],
        output_format=MatchClassifications,
    )
    if response.parsed_output is None:
        raise ValueError(f"no parsed output (stop_reason={response.stop_reason})")
    return response.parsed_output


def _resolve(result: MatchClassifications, units: list[EvidenceUnit]) -> JDMatchResult:
    """Validate the model's citations and enforce what a citation can prove.

    The status hierarchy is enforced in code, not trusted from the prompt:
    "evidenced" requires at least one cited *bullet*; a requirement whose
    only citations are skills/summary is downgraded to "mentioned"; one with
    no valid citations is "missing"."""
    by_index = {u.index: u for u in units}
    rows: list[MatchedRequirement] = []
    seen: set[str] = set()

    for req in result.requirements[:MAX_REQUIREMENTS]:
        requirement = req.requirement.strip()
        if not requirement or requirement.lower() in seen:
            continue
        seen.add(requirement.lower())

        evidence = [
            by_index[i] for i in dict.fromkeys(req.evidence_indices) if i in by_index
        ]
        has_bullet = any(u.kind == "bullet" for u in evidence)

        if evidence and has_bullet and req.status == "evidenced":
            status: MatchStatus = "evidenced"
        elif evidence:
            status = "mentioned"
        else:
            status = "missing"

        rows.append(
            MatchedRequirement(
                requirement=requirement,
                status=status,
                evidence=evidence,
                note=req.note.strip()[:MAX_NOTE_CHARS],
            )
        )

    return JDMatchResult(
        requirements=rows,
        evidenced=sum(r.status == "evidenced" for r in rows),
        mentioned=sum(r.status == "mentioned" for r in rows),
        missing=sum(r.status == "missing" for r in rows),
    )


async def match_jd(jd_text: str, parsed: ParseResponse) -> JDMatchResult:
    """Match a JD against a parsed CV. Raises JDMatchError on failure."""
    if not jd_match_enabled():
        raise JDMatchError(
            "JD matching isn't configured on this server (no ANTHROPIC_API_KEY)."
        )
    units = build_evidence_units(parsed)
    if not units:
        raise JDMatchError(
            "The parsed CV has no bullets or skills to match against. "
            "Fix the parse first."
        )

    cache_path = _cache_path(jd_text, units)
    try:
        if disk_cache_enabled() and cache_path.exists():
            return JDMatchResult(**json.loads(cache_path.read_text()))
    except Exception:
        logger.exception("jd match cache read failed")

    try:
        result = await asyncio.wait_for(
            asyncio.to_thread(_classify, jd_text, units),
            timeout=MATCH_TIMEOUT_SECONDS,
        )
    except Exception as exc:
        logger.exception("jd match failed")
        raise JDMatchError("The match couldn't be completed. Try again.") from exc

    resolved = _resolve(result, units)
    if not disk_cache_enabled():
        return resolved
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(resolved.model_dump_json())
    except OSError:
        pass  # a read-only filesystem shouldn't break matching
    return resolved

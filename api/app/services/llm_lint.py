"""LLM-assisted content lint (Phase 2b): the judgment calls heuristics can't
make — responsibility-vs-impact phrasing, vague unevidenced claims, tense
consistency.

Design constraints, all deliberate:

- **Classification only, structurally.** The model's output is validated
  against a schema whose only fields are bullet coordinates, a rule id, and a
  short note — there is no field a rewrite could travel in. The authenticity
  principle is enforced by the schema, not the prompt.
- **Off by default.** Requires CONTENT_LLM=true and an ANTHROPIC_API_KEY.
- **Degrades gracefully.** Any failure (no key, timeout, refusal, bad
  output) logs and returns [] — deterministic findings always survive.
- **Cached by content hash** beside the parse cache, so re-parses are free.
- One batched call per CV on Haiku (cost routing per CLAUDE.md);
  high effort, which flagged the fewest false tense problems when measured.

Disclosed on /guide.
"""

import asyncio
import hashlib
import json
import logging
import os
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from app.models import Finding, ParseResponse, Severity
from app.services.content_lint import WEAK_OPENERS, content_finding
from app.services.disk_cache import disk_cache_enabled

logger = logging.getLogger("cvlinter.llm_lint")

MODEL = "claude-haiku-5-5"
LLM_TIMEOUT_SECONDS = 60.0  # a 35+-bullet CV can exceed 30s in one batched call
MAX_NOTE_CHARS = 140
PROMPT_VERSION = "llm-lint/v8"  # cache key: bump when prompt OR post-processing changes


class BulletClassification(BaseModel):
    role_index: int
    bullet_index: int
    rule: Literal["responsibility-phrasing", "vague-claim", "tense-inconsistent"]
    note: str  # what was observed — never replacement text


class LintClassifications(BaseModel):
    findings: list[BulletClassification]


SYSTEM_PROMPT = """You are a lint classifier for software engineers' CV bullets.

Classify each bullet against exactly three rules:

- responsibility-phrasing: the bullet describes a duty or responsibility
  rather than an accomplishment or impact (beyond merely starting with a weak
  verb — judge the substance).
- vague-claim: the bullet asserts an improvement or achievement with no
  evidence — no number, scale, comparison, or concrete specifics
  (e.g. "significantly improved performance").
- tense-inconsistent: the bullet's tense contradicts the role's status
  (past tense in a current role is acceptable for completed work; present
  tense in a past role is not; mixed tenses within one bullet are not).
  Present tense that describes what a system does or still does ("a
  service that runs", "used by 100+ people") is not a tense problem.

Only flag clear cases. A bullet may match multiple rules or none; most
bullets should match none. Never flag tense-inconsistent for completed work
described in past tense within a current role — that is correct usage. If a
bullet is truncated or cannot be assessed, do not flag it at all. The note
field states what you observed in at most 15 words, in everyday words a
job seeker would use (no jargon like "metric", "impact" or "quantify"),
plain punctuation, never an em dash. You classify only.
Never suggest rewrites, improved phrasings, or replacement text anywhere,
including the note."""

_UNASSESSABLE = re.compile(
    r"cannot (?:be )?(?:fully )?assess|truncated|fragment|incomplete", re.IGNORECASE
)

RULE_SEVERITY: dict[str, Severity] = {
    "responsibility-phrasing": "warning",
    "vague-claim": "warning",
    "tense-inconsistent": "info",
}

_RULE_MESSAGE = {
    "responsibility-phrasing": "describes a duty, not a result",
    "vague-claim": "makes a claim with no proof",
    "tense-inconsistent": "mixes past and present tense",
}

_RULE_WHY = {
    "responsibility-phrasing": (
        "Recruiters skim for results. A duty reads like a job ad, not "
        "something you did."
    ),
    "vague-claim": (
        "A claim with no proof reads as filler. A number or a specific "
        "detail makes it believable."
    ),
    "tense-inconsistent": (
        "Use present tense for your current job and past tense for "
        "finished work. Mixing them reads as unedited."
    ),
}


def llm_lint_enabled() -> bool:
    return os.environ.get("CONTENT_LLM", "").lower() in ("1", "true", "yes") and bool(
        os.environ.get("ANTHROPIC_API_KEY")
    )


def _bullet_payload(parsed: ParseResponse) -> list[dict]:
    payload = []
    for i, job in enumerate(parsed.work_experience):
        if job.is_open_source_credit:
            continue
        for j, bullet in enumerate(job.bullets):
            payload.append(
                {
                    "role_index": i,
                    "role_label": job.employer or job.title or f"role {i + 1}",
                    "is_current_role": job.end_date == "Present",
                    "bullet_index": j,
                    "text": bullet,
                }
            )
    return payload


def _cache_path(payload: list[dict]) -> Path:
    key = hashlib.sha256(
        json.dumps([PROMPT_VERSION, MODEL, payload], sort_keys=True).encode()
    ).hexdigest()
    cache_dir = Path(os.environ.get("PARSE_CACHE_DIR", ".cache")) / "llm"
    return cache_dir / f"{key}.json"


def _classify(payload: list[dict]) -> LintClassifications:
    import anthropic

    client = anthropic.Anthropic()
    response = client.messages.parse(
        model=MODEL,
        max_tokens=16000,  # thinking counts toward it
        output_config={"effort": "high"},
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": json.dumps(payload)}],
        output_format=LintClassifications,
    )
    if response.parsed_output is None:
        raise ValueError(f"no parsed output (stop_reason={response.stop_reason})")
    return response.parsed_output


def _to_findings(result: LintClassifications, parsed: ParseResponse) -> list[Finding]:
    findings = []
    seen: set[tuple[int, int, str]] = set()
    for c in result.findings:
        # ignore hallucinated coordinates
        if not (0 <= c.role_index < len(parsed.work_experience)):
            continue
        job = parsed.work_experience[c.role_index]
        if not (0 <= c.bullet_index < len(job.bullets)):
            continue
        key = (c.role_index, c.bullet_index, c.rule)
        if key in seen:
            continue
        seen.add(key)

        # the deterministic weak-opener rule already covers these bullets —
        # don't double-flag them for responsibility phrasing
        bullet = job.bullets[c.bullet_index].lower()
        if c.rule == "responsibility-phrasing" and bullet.startswith(WEAK_OPENERS):
            continue

        # Past tense in a current role is correct usage for completed work,
        # but the model keeps flagging it despite prompt instructions — so
        # tense checks apply to past roles only, enforced here.
        if c.rule == "tense-inconsistent" and job.end_date == "Present":
            continue

        # A note admitting the bullet couldn't be assessed is a non-finding.
        # The prompt forbids these; the model emits them anyway on mangled
        # bullets (fragments from bad parses), so enforce it here.
        if _UNASSESSABLE.search(c.note):
            continue

        label = job.employer or job.title or f"role {c.role_index + 1}"
        note = c.note.strip()[:MAX_NOTE_CHARS]
        findings.append(
            content_finding(
                c.rule,
                f"work_experience[{c.role_index}].bullets",
                RULE_SEVERITY[c.rule],
                job.bullets[c.bullet_index][:60],
                f"A bullet under {label} {_RULE_MESSAGE[c.rule]}"
                + (f" ({note})" if note else "")
                + ".",
                _RULE_WHY[c.rule],
            )
        )
    return findings


async def detect_llm_content(parsed: ParseResponse) -> list[Finding]:
    """Content-lane findings from the LLM classifier. Never raises."""
    if not llm_lint_enabled():
        return []
    payload = _bullet_payload(parsed)
    if not payload:
        return []

    cache_path = _cache_path(payload)
    try:
        if disk_cache_enabled() and cache_path.exists():
            return [Finding(**f) for f in json.loads(cache_path.read_text())]
    except Exception:
        logger.exception("llm lint cache read failed")

    try:
        result = await asyncio.wait_for(
            asyncio.to_thread(_classify, payload), timeout=LLM_TIMEOUT_SECONDS
        )
    except Exception:
        logger.exception("llm lint failed; continuing with deterministic findings")
        return []

    findings = _to_findings(result, parsed)
    if not disk_cache_enabled():
        return findings
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps([f.model_dump() for f in findings]))
    except OSError:
        pass
    return findings

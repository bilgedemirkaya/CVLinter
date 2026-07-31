"""Fix flow (Phase 4a): tighten a flagged bullet in the user's own voice.

The one feature that generates CV text, so the authenticity guardrails are
structural, not aspirational:

- The model composes ONLY from the user's original bullet and their answers
  to our questions. The prompt forbids invention; the fact guard enforces it
  in code — any number in the suggestion that doesn't appear in the user's
  own material rejects the suggestion outright.
- Nothing is applied automatically. The endpoint returns a suggestion; the
  user approves, edits, or rejects it client-side.
- Sonnet-class model: revision is judgment work, the documented reason to
  route above Haiku (CLAUDE.md cost routing). One short completion at the
  model's default sampling (claude-sonnet-5 deprecates the temperature
  parameter); the fact guard backstops phrasing freedom.
- Nothing is cached or stored: a revision request is interactive and
  personal.

Disclosed on /methodology (ships with the 4b export release).
"""

import asyncio
import json
import logging
import os
import re

from pydantic import BaseModel

logger = logging.getLogger("cvlinter.revision")

MODEL = "claude-sonnet-5"
REVISION_TIMEOUT_SECONDS = 30.0
METHOD_VERSION = "fix-flow/v2"
MAX_REVISED_CHARS = 350  # a bullet, not a paragraph


class Revision(BaseModel):
    """The model's output schema: one revised bullet, nothing else."""

    revised: str


class RevisionError(Exception):
    """The revision couldn't run or failed the fact guard."""


SYSTEM_PROMPT = """You tighten one bullet point from a software engineer's \
CV, in their own voice.

You are given the original bullet, the lint rule it was flagged for, and the
candidate's answers to follow-up questions about what they actually did.

Rewrite the bullet using ONLY facts, numbers, tools, and claims present in
the original bullet or the answers. Never add a number, technology, scale,
or outcome the candidate did not state. Keep their vocabulary where it
works; cut filler; lead with what happened, not what they were responsible
for. One sentence, no trailing period needed, under 40 words. Plain
punctuation, never an em dash.

If the answers contain no usable substance, return the original bullet
unchanged — an honest no-op beats an invented improvement."""


def revision_enabled() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


def _numbers(text: str) -> set[str]:
    """Numeric tokens, comma/point-insensitive: '10,000' and '10000' match."""
    return {m.replace(",", "").replace(".", "") for m in _NUMBER.findall(text)}


def check_fact_guard(revised: str, source_material: str) -> str | None:
    """The structural guard: every number in the suggestion must appear in
    the user's own material. Returns the first invented token, or None."""
    allowed = _numbers(source_material)
    for token in _numbers(revised):
        if token not in allowed:
            return token
    return None


def _generate(rule: str, bullet: str, answers: list[str], role_label: str) -> Revision:
    import anthropic

    client = anthropic.Anthropic()
    payload = {
        "rule": rule,
        "role": role_label,
        "original_bullet": bullet,
        "answers": answers,
    }
    response = client.messages.parse(
        model=MODEL,
        max_tokens=300,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": json.dumps(payload)}],
        output_format=Revision,
    )
    if response.parsed_output is None:
        raise ValueError(f"no parsed output (stop_reason={response.stop_reason})")
    return response.parsed_output


async def revise_bullet(
    rule: str, bullet: str, answers: list[str], role_label: str
) -> str:
    """One tightened bullet, composed from the user's material only.

    Raises RevisionError when unconfigured, on failure, or when the fact
    guard catches an invented number.
    """
    if not revision_enabled():
        raise RevisionError(
            "Suggestions aren't configured on this server (no ANTHROPIC_API_KEY)."
        )

    try:
        result = await asyncio.wait_for(
            asyncio.to_thread(_generate, rule, bullet, answers, role_label),
            timeout=REVISION_TIMEOUT_SECONDS,
        )
    except Exception as exc:
        logger.exception("revision failed")
        raise RevisionError("The suggestion couldn't be generated. Try again.") from exc

    revised = result.revised.strip()[:MAX_REVISED_CHARS]
    if not revised:
        raise RevisionError("The suggestion came back empty. Try again.")

    invented = check_fact_guard(revised, f"{bullet}\n" + "\n".join(answers))
    if invented is not None:
        logger.warning("fact guard rejected a suggestion (invented %r)", invented)
        raise RevisionError(
            "The suggestion invented a number you didn't state, so it was "
            "rejected. Try again, or include the real figure in your answer."
        )
    return revised

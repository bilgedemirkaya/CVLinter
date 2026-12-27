"""The 0-10 readiness estimate, computed in code from the match table."""

from app.match.models import MatchedAsk, MatchStatus, Readiness, ReadinessLabel

# Readiness weights: what each group earns, and how much an ask counts.
# Published on /guide#job-match; change them together.
_EARNS: dict[MatchStatus, float] = {
    "have": 1.0,
    "close": 0.6,
    "listed": 0.4,
    "missing": 0.0,
}


REQUIRED_WEIGHT = 2.0


NICE_WEIGHT = 1.0


def readiness(rows: list[MatchedAsk]) -> Readiness:
    """0 to 10: the share of what the job asks for that the CV shows, with
    must-haves counting double. 0-3 mismatch, 4-6 stretch, 7-10 apply."""
    weights = [REQUIRED_WEIGHT if r.required else NICE_WEIGHT for r in rows]
    possible = sum(weights)
    earned = sum(w * _EARNS[r.status] for w, r in zip(weights, rows, strict=True))
    score = round(10 * earned / possible) if possible else 0
    label: ReadinessLabel = (
        "apply" if score >= 7 else "stretch" if score >= 4 else "mismatch"
    )
    return Readiness(score=score, label=label)

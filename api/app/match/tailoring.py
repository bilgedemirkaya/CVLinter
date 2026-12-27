"""Ways to aim the CV at a job without adding a word: move bullets up, cut
one nothing asks for, ask whether a line hides a missing skill.
"""

from app.match.models import CVLine, MatchedAsk, TailorStep
from app.match.readiness import NICE_WEIGHT, REQUIRED_WEIGHT

MAX_STEPS_PER_KIND = 2  # 11 steps on one CV was a to-do list, not advice


MIN_BULLETS_TO_CUT = 4


def _entry_bullets(lines: list[CVLine]) -> dict[str, list[str]]:
    """Each entry's bullets, in CV order."""
    entries: dict[str, list[str]] = {}
    for line in lines:
        if line.entry and line.bullet:
            entries.setdefault(line.entry, []).append(line.bullet)
    return entries


def tailoring_steps(rows: list[MatchedAsk], lines: list[CVLine]) -> list[TailorStep]:
    """Changes that aim the CV at this job without adding a word: matching
    bullets to the top of their entry, a bullet nothing asks for cut from a
    long entry, and "did you use it here?" for a gap a line may hide."""
    relevance: dict[str, float] = {}
    cited: set[str] = set()
    for row in rows:
        # a bullet we're about to ask about is no candidate for cutting
        if row.could_show_in and row.could_show_in.bullet:
            cited.add(row.could_show_in.bullet)
        for line in row.lines:
            if line.bullet:
                cited.add(line.bullet)
                if row.status in ("have", "close"):
                    weight = REQUIRED_WEIGHT if row.required else NICE_WEIGHT
                    relevance[line.bullet] = relevance.get(line.bullet, 0) + weight

    moves, cuts = [], []
    for entry, bullets in _entry_bullets(lines).items():
        ranked = sorted(
            (b for b in bullets if relevance.get(b)),
            key=lambda b: (-relevance[b], bullets.index(b)),
        )
        order = ranked + [b for b in bullets if b not in ranked]
        if order != bullets:
            moves.append(
                TailorStep(
                    kind="move-up",
                    where=entry,
                    title=f"Put this first under {entry}",
                    reason="Recruiters read the first bullets of each job most.",
                    order=order,
                    source=order[0],
                )
            )
        unused = [b for b in bullets if b not in cited]
        if len(bullets) >= MIN_BULLETS_TO_CUT and unused:
            cuts.append(
                TailorStep(
                    kind="cut",
                    where=entry,
                    title=f"Cut this from {entry}",
                    reason="Nothing this job asks for points at it, and a "
                    "shorter CV keeps the reader on what matters.",
                    source=unused[-1],
                )
            )

    asks = [
        TailorStep(
            kind="ask",
            where=row.could_show_in.entry,
            title=f"Used {' or '.join(row.unshown[:2])} here?",
            reason="If you did, say so in this line, in your own words. "
            "If you didn't, leave it.",
            source=row.could_show_in.bullet,
        )
        for row in rows
        # only for named tools: "Used collaborate on design decisions here?"
        # isn't a question anyone can answer with a yes (seen 2026-12-27)
        if row.unshown
        and row.could_show_in
        and row.could_show_in.entry
        and row.could_show_in.bullet
    ]
    # entries come in CV order, so the first ones are the most recent jobs
    n = MAX_STEPS_PER_KIND
    return moves[:n] + asks[:n] + cuts[:n]

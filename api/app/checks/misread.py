"""Bullets the parser joined or cut, found by comparing them with the
file's own bullet lines (meta["fileBullets"], set in read.py).

A misread bullet is what hiring software sees, so it lowers the read
score. Its text is the parser's, not the candidate's, so writing checks
and tailoring leave it alone instead of judging a half sentence.
"""

import re

from app.models import ParseResponse

# Fewer words than this and a match is too likely to be chance.
MIN_WORDS = 4


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def file_bullets(parsed: ParseResponse) -> list[str]:
    meta = parsed.raw.get("meta") or {}
    lines = meta.get("fileBullets")
    return (
        [_norm(b) for b in lines if isinstance(b, str)]
        if isinstance(lines, list)
        else []
    )


def _merged(bullet: str, files: list[str]) -> int:
    """How many whole file bullets this one parsed bullet holds."""
    return sum(1 for f in files if len(f.split()) >= MIN_WORDS and f in bullet)


def _cut(bullet: str, after: list[str], files: list[str]) -> bool:
    """Is this bullet the start of a file bullet whose rest opens one of the
    bullets after it? The rest has to land somewhere: a file bullet that
    only looks longer (a header joined on) is not a cut."""
    if len(bullet.split()) < MIN_WORDS or bullet in files:
        return False
    for f in files:
        if f.startswith(bullet) and len(f) > len(bullet):
            rest = f[len(bullet) :].strip()
            if any(b.startswith(rest[:40]) for b in after if rest):
                return True
    return False


def misread_roles(parsed: ParseResponse) -> dict[int, tuple[int, int]]:
    """Role index -> (bullets joined, bullets cut) for each role whose
    parsed bullets don't line up with the file's own."""
    files = file_bullets(parsed)
    if not files:
        return {}
    misread = {}
    for i, job in enumerate(parsed.work_experience):
        bullets = [_norm(b) for b in job.bullets]
        joined = sum(n - 1 for b in bullets if (n := _merged(b, files)) >= 2)
        cut = sum(_cut(b, bullets[j + 1 :], files) for j, b in enumerate(bullets))
        if joined or cut:
            misread[i] = (joined, cut)
    return misread

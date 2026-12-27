"""Fuzzy term matching shared by the detection services.

How we decide whether two skill spellings refer to the same thing — raw CV
text vs Affinda's normalization ("REST APIs" vs "RESTful API"), or a raw term
vs the skills-section text. Deliberately forgiving: plurals, prefixes, +/#
suffixes, and acronym expansions all count as the same term.
"""

import re
from collections.abc import Mapping

from app.models import ApprovedFix


def tokens(text: str) -> set[str]:
    return {t for t in re.split(r"[^a-z0-9+#]+", text.lower()) if t}


def token_match(x: str, y: str) -> bool:
    if x == y:
        return True
    # "c++"/"c#" ~ "c"
    if x.strip("+#") == y.strip("+#"):
        return True
    # "rest"/"restful", "api"/"apis", "architecting"/"architecture"
    if min(len(x), len(y)) >= 3 and (x.startswith(y) or y.startswith(x)):
        return True
    return len(x) >= 6 and len(y) >= 6 and x[:6] == y[:6]


def tokens_overlap(a: set[str], b: set[str]) -> bool:
    return any(token_match(x, y) for x in a for y in b)


def is_acronym_of(raw: str, name: str) -> bool:
    """ "AWS" ~ "Amazon Web Services", "CNNs" ~ "Convolutional Neural Networks"."""
    letters = re.sub(r"[^a-z]", "", raw.lower())
    initials = "".join(w[0] for w in re.findall(r"[a-z]+", name.lower()))
    return len(letters) > 1 and initials in (letters, letters.rstrip("s"))


# The preview's inline editor marks bold with **markers** (export_pdf turns
# them into <strong>). They live in the fix text, so anything that reads that
# text as prose has to look past them: a bolded opener is still an opener.
BOLD_MARKER = "**"
BOLD_PATTERN = re.compile(r"\*\*(.+?)\*\*", re.DOTALL)


def without_bold(text: str) -> str:
    return BOLD_PATTERN.sub(r"\1", text)


# A link in CV text. Bare domains are deliberately excluded except for the two
# code hosts: "Node.js" and "cv-linter.vercel.app" are not distinguishable by
# shape, and guessing wrong turns a skill into a hyperlink.
URL_PATTERN = re.compile(r"https?://\S+|(?:github\.com|gitlab\.com)/\S+")
# CVs write links inside brackets or at the end of a sentence, and \S+ eats the
# punctuation with them: "(github.com/x)" would link to "github.com/x)".
URL_TRAILING = ".,;:)]}>\"'"


def _collapsed(value: str | None) -> str:
    return " ".join(value.split()) if value else ""


def role_label(employer: str | None, title: str | None) -> str:
    """The label a role's edits and bullet order are keyed by. One
    definition, so the export, its fixes and job match tailoring can never
    disagree about which role a change belongs to."""
    return _collapsed(employer) or _collapsed(title) or "role"


def project_label(name: str | None) -> str:
    """role_label's counterpart for a project."""
    return _collapsed(name) or "project"


# A fix is identified by WHERE it sits plus the text it replaces. Text alone
# collides: two roles can both be titled "Software Engineer", and keying on
# the title rewrote both when the user edited one. Live 2026-09-02.
FixKey = tuple[str, str]  # (where, original)


def fix_map(fixes: list[ApprovedFix]) -> dict[FixKey, str]:
    return {(fix.where, fix.original): fix.revised for fix in fixes}


def revision_for(
    source: str, where: str, overrides: Mapping[FixKey, str]
) -> str | None:
    """The user's revision for this piece, or None if they made none.

    Distinct from export_pdf._shown because "is there a fix for this?" and "what do I
    render?" are different questions: the add-slot sentinels probe the first,
    and answering with the source text would render the sentinel itself.

    Falls back to an unscoped key, which is what a fix carries when the
    client sent no location."""
    revised = overrides.get((where, source))
    return overrides.get(("", source)) if revised is None else revised

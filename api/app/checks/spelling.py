"""Spelling check for CV text.

Precision over recall: a tech CV is full of words a general dictionary has
never seen (frontend, auth, Kubernetes, the candidate's own project names),
and a false "typo" on one of them costs more trust than a missed real one.
So a word is only flagged when all of these hold:

- it isn't in the dictionary, the tech word list, or the CV's own skills
- it isn't a British spelling of a dictionary word (analysed, behaviour)
- it isn't glued to a hyphen, apostrophe, dot or slash (line-break
  hyphenation, contractions, file names, URLs)
- exactly one letter is off from a word people actually use, and that
  word is common. Capitalized words need a much more common match, since
  most of them are names ("Deniz" is one letter from "denim").

Measured on the 31-CV corpus before shipping: the real typos it finds
include "Sofware", "Deveopment" and "usin"; British spellings, names and
tech words pass.
"""

import re

from spellchecker import SpellChecker

_CHECKER = SpellChecker(distance=1)

# Words engineers write that the general dictionary doesn't know. Each one
# was a false alarm on the corpus or is its obvious sibling.
TECH_WORDS = frozenset(
    {
        "admin",
        "admins",
        "algo",
        "algos",
        "eval",
        "evals",
        "analytics",
        "async",
        "auth",
        "backend",
        "backends",
        "codebase",
        "recommender",
        "recommenders",
        "codebases",
        "dataset",
        "datasets",
        "devops",
        "dockerized",
        "fintech",
        "frontend",
        "frontends",
        "fullstack",
        "hackathon",
        "hackathons",
        "linter",
        "linting",
        "microservice",
        "microservices",
        "middleware",
        "monorepo",
        "multiplayer",
        "onboarding",
        "refactor",
        "refactored",
        "refactoring",
        "repo",
        "repos",
        "runtime",
        "runtimes",
        "serverless",
        "tech",
        "toolchain",
        "webhook",
        "webhooks",
    }
)

# British endings and their American forms, which is what the dictionary
# holds. A word that becomes a dictionary word under one of these is spelled
# correctly, just not in American.
_BRITISH_TO_AMERICAN = (
    (re.compile(r"isation(s?)$"), r"ization\1"),
    (re.compile(r"is(e|ed|es|er|ers|ing)$"), r"iz\1"),
    (re.compile(r"ys(e|ed|es|ing)$"), r"yz\1"),
    (re.compile(r"our(s|ed|ing|al|ally|ite|ites)?$"), r"or\1"),
    (re.compile(r"ence$"), "ense"),
    (re.compile(r"tre(s?)$"), r"ter\1"),
    (re.compile(r"ll(ed|ing|er|ers)$"), r"l\1"),
    (re.compile(r"ogue(s?)$"), r"og\1"),
    (re.compile(r"mme(s?)$"), r"m\1"),
)

# Words of four letters or more, not touching anything that makes them part
# of a longer token: hyphens (incl. the non-breaking ones PDFs use for line
# breaks), apostrophes, dots, slashes, @, digits.
# \u2019 right quote (curly apostrophe), \u2010 hyphen, \u2011 non-breaking hyphen
_JOINERS = "\\w./@'\u2019\u2010\u2011-"
_WORD = re.compile(rf"(?<![{_JOINERS}])([A-Za-z][a-z]{{3,}})(?![{_JOINERS}])")

# The tail of a word a PDF broke across lines: "com- menting".
_AFTER_BROKEN_HYPHEN = re.compile("[\u2010\u2011-]\\s+$")

# How common the suggested word must be (pyspellchecker's frequency counts).
# Lowercase: rules out guesses like "automized" -> "atomized" (83). Capitalized:
# rules out names, "Deniz" -> "denim" (970), against "Sofware" -> "software"
# (11,710).
_MIN_FREQUENCY = 1_000
_MIN_FREQUENCY_CAPITALIZED = 5_000


def _british_spelling(word: str) -> bool:
    for pattern, american in _BRITISH_TO_AMERICAN:
        candidate = pattern.sub(american, word)
        if candidate != word and _CHECKER.known([candidate]):
            return True
    return False


def _suggestion(word: str, known: frozenset[str]) -> str | None:
    lowered = word.lower()
    if lowered in TECH_WORDS or lowered in known or _CHECKER.known([lowered]):
        return None
    if _british_spelling(lowered):
        return None
    correction = _CHECKER.correction(lowered)
    if not correction or correction == lowered:
        return None
    floor = _MIN_FREQUENCY_CAPITALIZED if word[0].isupper() else _MIN_FREQUENCY
    if _CHECKER.word_frequency[correction] < floor:
        return None
    return correction


def misspellings(
    text: str, known: frozenset[str] = frozenset()
) -> list[tuple[str, str]]:
    """(word as written, suggested spelling) for each likely typo in text,
    first occurrence only. `known` holds lowercase words the CV itself
    vouches for, its listed skills."""
    found: dict[str, str] = {}
    for match in _WORD.finditer(text):
        word = match.group(1)
        if word in found or _AFTER_BROKEN_HYPHEN.search(text, 0, match.start()):
            continue
        suggestion = _suggestion(word, known)
        if suggestion:
            found[word] = suggestion
    return list(found.items())

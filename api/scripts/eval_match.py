"""Measure the job-match prompt on fixed (CV, job post) pairs.

    uv run python scripts/eval_match.py CASES.json [--runs N] [--ablate]

CASES.json lists [parsed_cv.json, job_post.txt] pairs. The CVs are real
people's, so they stay outside the repo. Each run calls the model (one
Haiku call per pair) and puts the answer through the same code checks the
app uses, so the numbers describe what a visitor would see.

--ablate removes one prompt rule at a time and reports how far each
version lands from the current prompt, next to how far the current prompt
lands from itself. A rule whose removal stays inside that noise isn't
doing anything measurable. Prints counts and labels only, never CV text.

Needs: an Anthropic key and your own CV and job post files.
"""

import argparse
import asyncio
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parents[1]))

from dotenv import load_dotenv

load_dotenv(Path(__file__).parents[2] / ".env")

from app.match import cv_lines, jd_match  # noqa: E402
from app.models import ParseResponse  # noqa: E402

PROVIDERS = re.compile(
    r"\b(coursera|udemy|edx|udacity|pluralsight|linkedin learning|youtube|"
    r"freecodecamp|codecademy|leetcode|aws certified|google certified)\b",
    re.IGNORECASE,
)
FACTS = ("country_code", "city", "years", "level", "title", "work_mode")


def run_pair(cv: ParseResponse, jd_text: str) -> dict[str, Any]:
    lines = cv_lines.build_cv_lines(cv)
    timeline = cv_lines.cv_timeline(cv)
    candidate = {"level": "", "target_role": ""}  # judged from the timeline
    raw = asyncio.run(jd_match.classify(jd_text, lines, timeline, candidate))
    result = jd_match.resolve(raw, lines, jd_text)
    notes = [r.note for r in result.asks] + [r.next_step or "" for r in result.asks]
    return {
        "readiness": result.readiness,
        "asks": len(result.asks),
        "status": {
            s: getattr(result, s) for s in ("have", "close", "listed", "missing")
        },
        "required": sum(r.required for r in result.asks),
        "steps": sum(r.next_step is not None for r in result.asks),
        "facts": {f: getattr(result.job, f) for f in FACTS},
        "pay": bool(result.posted_pay),
        "dashes": sum("\u2014" in n for n in notes),
        # steps the code throws away for talking about the CV
        "cv_talk": sum(
            bool(a.next_step and jd_match.WRITING_ADVICE.search(a.next_step))
            for a in raw.asks
        ),
        "providers": sum(bool(PROVIDERS.search(n)) for n in notes),
        "rows": {r.ask.lower(): r.status for r in result.asks},
    }


def run_all(prompt: str, cases: list[tuple[ParseResponse, str]]) -> list[dict]:
    # every thread runs the same prompt, so it's set once, before any start;
    # a swap per thread let one thread measure another's prompt
    original = jd_match.SYSTEM_PROMPT
    jd_match.SYSTEM_PROMPT = prompt  # read at call time by classify
    try:
        with ThreadPoolExecutor(max_workers=6) as pool:
            return list(pool.map(lambda c: run_pair(*c), cases))
    finally:
        jd_match.SYSTEM_PROMPT = original


def distance(a: dict, b: dict) -> float:
    """How far two answers for the same pair are, in readiness points plus
    one point per changed fact and per shifted group share."""
    d = abs(a["readiness"] - b["readiness"])
    d += sum(a["facts"][f] != b["facts"][f] for f in FACTS)
    d += a["pay"] != b["pay"]
    na, nb = max(a["asks"], 1), max(b["asks"], 1)
    d += sum(abs(a["status"][s] / na - b["status"][s] / nb) for s in a["status"]) * 5
    return round(d, 2)


def mean(values: list[float]) -> float:
    return round(sum(values) / len(values), 2)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cases")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--ablate", action="store_true")
    ap.add_argument("--controls", action="store_true")
    ap.add_argument("--prompt", help="file holding a prompt to test instead")
    args = ap.parse_args()

    cases = [
        (ParseResponse(**json.loads(Path(cv).read_text())), Path(jd).read_text())
        for cv, jd in json.loads(Path(args.cases).read_text())
    ]
    current = jd_match.SYSTEM_PROMPT
    candidate = Path(args.prompt).read_text() if args.prompt else None

    base = [run_all(current, cases) for _ in range(args.runs)]
    noise = [
        distance(base[i][p], base[j][p])
        for p in range(len(cases))
        for i in range(len(base))
        for j in range(i + 1, len(base))
    ]
    print(f"current prompt: {len(current.split())} words")
    for p in range(len(cases)):
        print(
            f"  pair {p + 1}: readiness {[r[p]['readiness'] for r in base]}"
            f" asks {[r[p]['asks'] for r in base]} steps {base[0][p]['steps']}"
            f" dash/cv/prov {base[0][p]['dashes']}/{base[0][p]['cv_talk']}/"
            f"{base[0][p]['providers']}"
        )
    print(f"noise (current vs itself): mean {mean(noise) if noise else 0}")

    def score(prompt: str, label: str) -> None:
        out = run_all(prompt, cases)
        dists = [distance(out[p], base[0][p]) for p in range(len(cases))]
        print(
            f"{label:34} words {len(prompt.split()):4}  distance {mean(dists):5}"
            f"  readiness {[o['readiness'] for o in out]}"
            f"  asks {[o['asks'] for o in out]}"
            f"  dash/cv/prov {sum(o['dashes'] for o in out)}/"
            f"{sum(o['cv_talk'] for o in out)}/{sum(o['providers'] for o in out)}"
        )

    if candidate:
        score(candidate, "candidate prompt")
    if args.controls:
        # Edits that change no meaning: how much any edit moves the
        # answers, to compare a real change against.
        for label, variant in (
            ("control: trailing newline", current + "\n"),
            ("control: 'Input:' -> 'Given:'", current.replace("Input:", "Given:")),
            (
                "control: 'plain' -> 'simple'",
                current.replace("Plain everyday", "Simple everyday"),
            ),
        ):
            score(variant, label)
    if args.ablate:
        for name, chunk in RULES:
            assert chunk in current, name
            score(current.replace(chunk, ""), f"without {name}")


# Each rule as it appears in the prompt, removable on its own.
RULES: list[tuple[str, str]] = [
    ("merge-duplicates", "Merge duplicates. "),
    (
        "one-thing-per-ask",
        'One thing per ask: "Python and PyTorch" is two asks.\n   ',
    ),
    ("at-most-15", "At most 15, fewer is better than padded. "),
    (
        "plain-ask-words",
        "Write each\n   one in plain, short words, the way a person would say it. ",
    ),
    (
        "same-meaning-counts",
        '\n     Same meaning in other words counts ("built a CI/CD pipeline" shows'
        '\n     "automated deployments"), but only when the work really shows it.',
    ),
    (
        "years-use-timeline",
        '   For years of experience ("5+ years of backend work"), use the timeline:'
        "\n   if their jobs add up to enough, it's have, citing a work line from the"
        "\n   most relevant job.\n",
    ),
    (
        "check-every-line",
        "   Before calling something listed or missing, check every work line for"
        "\n   it by name. ",
    ),
    (
        "dont-overcite",
        "Cite the lines that most directly show each ask; don't cite\n   one line"
        " for many asks unless it truly shows each of them.",
    ),
    (
        "be-strict",
        "Be strict: calling something a match when\nit isn't hurts the candidate"
        " more than an honest gap.",
    ),
    (
        "note-style",
        '"note" says what you found in at most 15 words. Plain everyday English,'
        " no\njargon.",
    ),
    (
        "step-examples",
        " Things a person does: use it at work, build a small side project\n   with"
        " it, contribute to an open source project that uses it, or take a\n  "
        " course on it.",
    ),
    (
        "step-specific",
        ' Be specific to the ask ("Build a small API on AWS Lambda"\n   beats'
        ' "learn AWS").',
    ),
    (
        "step-no-cv-writing",
        " Never mention the CV,\n   writing, describing or documenting anything.",
    ),
]

if __name__ == "__main__":
    main()

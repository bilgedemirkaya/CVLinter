"""Build the landing page's sample report.

A fictional engineer's CV, shaped like an Affinda response and run through
the REAL pipeline (deterministic rules only; no network, no credits). The
output is committed at web/src/data/sample-report.json so the landing page
can show a full report in one click. The person is invented; the analysis
is not.

Rerun after detector or scoring changes:

    uv run python scripts/build_sample_report.py
"""

import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.mapper import map_resume
from app.services.report import deterministic_findings
from app.services.score import compute_score

OUT_PATH = (
    Path(__file__).resolve().parent.parent.parent
    / "web"
    / "src"
    / "data"
    / "sample-report.json"
)

_NOVA_BULLETS = (
    "• Cut p95 dashboard load time 44%, from 2.7s to 1.5s, by moving "
    "aggregation into Postgres materialized views\n"
    "• Responsible for the ingestion pipeline and the weekly on-call rotation\n"
    "• Built internal prototypes with Lovable so support teams could test "
    "admin flows before engineering built them"
)

_BRIGHTCART_BULLETS = (
    "• I designed the checkout A/B testing framework used by three product teams\n"
    "• Migrated the legacy order service from a Rails monolith to five "
    "TypeScript services behind an API gateway, coordinating the rollout "
    "across web and mobile clients, writing migration runbooks for every "
    "stage, and pairing with support engineers through the cutover window "
    "so no customer orders were lost"
)

_RAW_TEXT = f"""Jordan Reyes
Berlin, Germany · jordan.reyes@example.com · jordanreyes.dev · github.com/jordanreyes

SUMMARY
Passionate full-stack engineer with a proven track record of building scalable products.

SKILLS
Languages: TypeScript, Python, Go
Frontend: React, Next.js
Infrastructure: AWS, Docker, Terraform

EXPERIENCE
Senior Software Engineer, Nova Analytics — Mar 2022 to Present
{_NOVA_BULLETS}

Software Engineer, Brightcart — Jun 2019 to Feb 2022
{_BRIGHTCART_BULLETS}

PROJECTS
Meshpad
• Open source collaborative whiteboard with CRDT sync and offline support (github.com/jordanreyes/meshpad)

EDUCATION
BSc Computer Science, TU Berlin — Oct 2015 to May 2019
"""


def _skill(
    raw: str,
    name: str,
    section: str = "skills",
    category: str | None = None,
) -> dict[str, Any]:
    parsed: dict[str, Any] = {
        "name": name,
        "type": "Specialized Skill",
        "isSoftware": True,
        "source": {"section": section},
    }
    if category:
        parsed["category"] = category
    return {"raw": raw, "parsed": parsed}


SAMPLE_DOC: dict[str, Any] = {
    "data": {
        "rawText": _RAW_TEXT,
        "candidateName": {
            "raw": "Jordan Reyes",
            "parsed": {"firstName": "Jordan", "familyName": "Reyes"},
        },
        "email": [{"raw": "jordan.reyes@example.com"}],
        # deliberately no phone: the report shows the finding and the
        # preview offers "+ phone"
        "phoneNumber": [],
        "location": {
            "raw": "Berlin, Germany",
            "parsed": {
                "formatted": "Berlin, Germany",
                "city": "Berlin",
                "countryCode": "DE",
            },
        },
        # as Affinda totals it: Jun 2019 to now
        "totalYearsExperience": {"parsed": 7.5},
        "website": [{"raw": "jordanreyes.dev"}, {"raw": "github.com/jordanreyes"}],
        "summary": {
            "raw": "Passionate full-stack engineer with a proven track record "
            "of building scalable products."
        },
        "workExperience": [
            {
                "raw": "Senior Software Engineer\nNova Analytics\n"
                f"Mar 2022 – Present\n{_NOVA_BULLETS}",
                "parsed": {
                    "jobTitle": {"raw": "Senior Software Engineer"},
                    "organization": {"raw": "Nova Analytics"},
                    "jobDescription": {"raw": _NOVA_BULLETS},
                    "dates": {"startDate": "2022-03-01", "isCurrent": True},
                },
            },
            {
                "raw": "Software Engineer\nBrightcart\n"
                f"Jun 2019 – Feb 2022\n{_BRIGHTCART_BULLETS}",
                "parsed": {
                    "jobTitle": {"raw": "Software Engineer"},
                    "organization": {"raw": "Brightcart"},
                    "jobDescription": {"raw": _BRIGHTCART_BULLETS},
                    "dates": {"startDate": "2019-06-01", "endDate": "2022-02-28"},
                },
            },
        ],
        "education": [
            {
                "raw": "BSc Computer Science, TU Berlin — Oct 2015 to May 2019",
                "parsed": {
                    "organization": {"raw": "TU Berlin"},
                    "accreditation": {"raw": "BSc"},
                    "educationMajor": [{"raw": "Computer Science"}],
                    "dates": {"startDate": "2015-10-01", "endDate": "2019-05-31"},
                },
            }
        ],
        "project": [
            {
                "raw": "Meshpad\n• Open source collaborative whiteboard with "
                "CRDT sync and offline support (github.com/jordanreyes/meshpad)",
                "parsed": {
                    "title": {"raw": "Meshpad"},
                    "description": {
                        "raw": "• Open source collaborative whiteboard with "
                        "CRDT sync and offline support "
                        "(github.com/jordanreyes/meshpad)"
                    },
                },
            }
        ],
        "skill": [
            _skill("TypeScript", "TypeScript"),
            _skill("Python", "Python (Programming Language)"),
            _skill("Go", "Go (Programming Language)"),
            _skill("React", "React.js"),
            _skill("Next.js", "Next.js"),
            _skill("AWS", "Amazon Web Services"),
            _skill("Docker", "Docker (Software)"),
            _skill("Terraform", "Terraform"),
            # evidenced in a bullet but absent from the skills section
            _skill("Postgres", "Postgres", section="workExperience"),
            # a cross-domain rename from the parser's taxonomy: shows the
            # report doesn't blame the candidate for it
            _skill(
                "Lovable",
                "Water Supply",
                section="workExperience",
                category="Energy and Utilities",
            ),
        ],
    },
    "meta": {"pages": [{"pageIndex": 0}], "isOcrd": False, "ready": True},
}


def main() -> None:
    doc = SAMPLE_DOC
    parsed = map_resume(doc)
    parsed.findings = deterministic_findings(doc, parsed)
    parsed.score = compute_score(parsed)
    # Slim the raw payload for the web bundle: the preview needs the raw
    # text (skills section slice) and the page count (fit target).
    parsed.raw = {
        "data": {"rawText": _RAW_TEXT},
        "meta": {"pages": [{"pageIndex": 0}]},
    }

    OUT_PATH.parent.mkdir(exist_ok=True)
    OUT_PATH.write_text(parsed.model_dump_json(indent=2) + "\n")

    score = parsed.score
    print(f"wrote {OUT_PATH}")
    print(f"score: {score.overall if score else '-'}")
    for finding in parsed.findings:
        print(
            f"  [{finding.severity}] {finding.rule or 'parse'}: {finding.message[:80]}"
        )


if __name__ == "__main__":
    main()

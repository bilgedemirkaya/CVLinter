"""Build the sample report's job match: a made-up job post, matched against
the sample CV, with its interview questions.

    uv run python scripts/build_sample_match.py

Two live Haiku calls, so unlike build_sample_report.py this one is not run
by ./check.sh: rerun it by hand after a job match or interview prep prompt
change. The output is committed at web/src/data/sample-match.json, so
/sample shows a full match with no AI call per visit. The job and the
company are invented; the match is real.

Needs: an Anthropic key in .env.
"""

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")

from app.match.jd_match import match_jd  # noqa: E402
from app.match.questions import interview_questions  # noqa: E402
from app.models import Profile  # noqa: E402
from app.parsing.mapper import map_resume  # noqa: E402
from scripts.build_sample_report import SAMPLE_DOC_PATH  # noqa: E402

OUT_PATH = (
    Path(__file__).resolve().parent.parent.parent
    / "web"
    / "src"
    / "data"
    / "sample-match.json"
)

JOB_POST = """Senior Backend Engineer, Payments
Ledgerline · Berlin, hybrid (2 days in the office)
€85,000 to €105,000 a year

Ledgerline runs card payments for 4,000 online shops. We're hiring a senior
backend engineer for the team that moves money: authorisations, refunds
and payouts.

What you'll do
- Design and run Python services that process payment events from Kafka
- Own PostgreSQL schemas and query performance for our busiest tables
- Run services on Kubernetes in AWS, and share the on-call rotation
- Work with product to shape new payment features from the first sketch

What we're looking for
- 5+ years building backend services in production
- Strong Python, and solid PostgreSQL
- Experience with event-driven systems (Kafka or similar)
- Kubernetes in production
- You explain technical trade-offs clearly to non-engineers

Nice to have
- Payment systems or PCI DSS experience
- Go
"""


async def main() -> None:
    doc = json.loads(SAMPLE_DOC_PATH.read_text())
    parsed = map_resume(doc)
    match = await match_jd(JOB_POST, parsed, [], Profile())
    questions = await interview_questions(JOB_POST, parsed, match.asks, [], Profile())
    out = {
        "jd_text": JOB_POST,
        "match": match.model_dump(mode="json"),
        "questions": questions.model_dump(mode="json")["questions"],
    }
    OUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    print(
        f"wrote {OUT_PATH.name}: {match.have} have, {match.close} close, "
        f"{match.missing} missing, readiness {match.readiness}, "
        f"{len(out['questions'])} questions"
    )


if __name__ == "__main__":
    asyncio.run(main())

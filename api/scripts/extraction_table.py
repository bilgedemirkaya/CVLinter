# ruff: noqa: RUF001  (the made-up Turkish names use dotless i)
"""What four readers pull from three made-up CVs (docs/extraction-table.md).

    uv run python scripts/extraction_table.py --build    # write the PDFs
    uv run --with pymupdf4llm python scripts/extraction_table.py

The readers: Affinda (what an ATS stores), pdfplumber as it comes, our own
reader's text (pdfplumber plus column order), and pymupdf4llm (the
Markdown many AI pipelines feed a model). Every CV here is made up, so its
true content is known and each reader is scored against it.

Affinda is scored on its fields, since that is what hiring software keeps.
The text readers are scored on their text, since that is what a model is
fed. One Affinda credit per CV the first time; DISK_CACHE keeps re-runs
free. pymupdf4llm is AGPL, so it is never a project dependency: pass it
with --with.

Needs: Affinda settings in .env (first run only).
"""

import asyncio
import io
import os
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")

from app.models import ParseResponse  # noqa: E402
from app.parsing.extract import extract_text  # noqa: E402
from app.parsing.mapper import map_resume  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
OUT_DIR = ROOT / "docs" / "extraction"
TABLE = ROOT / "docs" / "extraction-table.md"

Job = dict[str, Any]

CVS: list[dict[str, Any]] = [
    {
        "file": "one-column.pdf",
        "layout": "One column, plain headings",
        "name": "Mira Okafor",
        "email": "mira.okafor@example.com",
        "phone": "+44 20 7946 0012",
        "location": "London, UK",
        "headings": ["Experience", "Skills", "Education"],
        "skills": ["Python", "FastAPI", "PostgreSQL", "Redis", "Docker", "AWS"],
        "jobs": [
            {
                "title": "Senior Backend Engineer",
                "employer": "Northwind Logistics",
                "dates": "Mar 2022 – Present",
                "bullets": [
                    "Cut p95 API latency 38%, from 210ms to 130ms, by moving "
                    "route lookups into a Redis cache",
                    "Led the move of 14 cron jobs to an event queue, ending "
                    "the nightly failures that paged on-call twice a week",
                    "Built the carrier rate service in FastAPI, now handling "
                    "2M quotes a day",
                ],
            },
            {
                "title": "Software Engineer",
                "employer": "Brightline Health",
                "dates": "Jul 2019 – Feb 2022",
                "bullets": [
                    "Wrote the appointment sync between two clinic systems, "
                    "removing 300 manual edits a week",
                    "Added PostgreSQL row-level security to the patient API",
                ],
            },
        ],
        "education": "BSc Computer Science, University of Leeds",
    },
    {
        "file": "sidebar.pdf",
        "layout": "Two columns: contact and skills in a left sidebar",
        "name": "Tomás Lindqvist",
        "email": "tomas.lindqvist@example.com",
        "phone": "+44 20 7946 0345",
        "location": "Stockholm, Sweden",
        "headings": ["Experience", "Skills", "Education"],
        "skills": ["TypeScript", "React", "Next.js", "Node.js", "GraphQL", "Kafka"],
        "jobs": [
            {
                "title": "Frontend Lead",
                "employer": "Fjord Payments",
                "dates": "Jan 2021 – Present",
                "bullets": [
                    "Rebuilt the checkout in React, lifting completed "
                    "payments 9% across 40,000 daily sessions",
                    "Set up visual regression tests that caught 60 layout "
                    "bugs before release in the first year",
                    "Mentored four engineers through their first on-call rotation",
                ],
            },
            {
                "title": "Full-Stack Developer",
                "employer": "Kettle Studio",
                "dates": "Aug 2017 – Dec 2020",
                "bullets": [
                    "Shipped a GraphQL gateway over six REST services for a "
                    "retail client",
                    "Moved order events to Kafka, so stock counts updated in "
                    "seconds instead of hourly",
                ],
            },
        ],
        "education": "MSc Software Engineering, KTH Royal Institute of Technology",
    },
    {
        "file": "tricky.pdf",
        "layout": "One column, spaced-out headings, dates on the right, "
        "skills in a table",
        "name": "Çağla Şenöz",
        "email": "cagla.senoz@example.com",
        "phone": "+90 212 555 01 23",
        "location": "İstanbul, Türkiye",
        "headings": ["Experience", "Skills", "Education"],
        "skills": ["Go", "Kubernetes", "Terraform", "gRPC", "Prometheus", "Python"],
        "jobs": [
            {
                "title": "Platform Engineer",
                "employer": "Boğaziçi Cloud",
                "dates": "Sep 2021 – Present",
                "bullets": [
                    "Ran 120 Kubernetes services across three regions with "
                    "99.95% uptime over two years",
                    "Cut cloud spend 22% by right-sizing node pools with "
                    "Prometheus usage data",
                    "Wrote the Terraform modules every product team now uses "
                    "to create a new service",
                ],
            },
            {
                "title": "Backend Developer",
                "employer": "Kadıköy Labs",
                "dates": "Jun 2018 – Aug 2021",
                "bullets": [
                    "Built gRPC services in Go for a ride-sharing pilot used "
                    "by 8,000 riders",
                    "Replaced a nightly batch with streaming updates, so "
                    "driver payouts showed the same day",
                ],
            },
        ],
        "education": "BSc Computer Engineering, Boğaziçi University",
    },
]

BASE_CSS = """
@page { size: A4; margin: 16mm; }
body { font-family: 'DejaVu Sans', sans-serif; font-size: 9.5pt; color: #111; }
h1 { font-size: 20pt; margin: 0; }
h2 { font-size: 11pt; margin: 14px 0 6px; border-bottom: 1px solid #999; }
.job { margin-bottom: 8px; }
.head { font-weight: bold; }
ul { margin: 4px 0 0 16px; padding: 0; }
li { margin-bottom: 2px; }
"""


def _jobs_html(cv: dict[str, Any], dates_right: bool = False) -> str:
    parts = []
    for job in cv["jobs"]:
        bullets = "".join(f"<li>{b}</li>" for b in job["bullets"])
        if dates_right:
            head = (
                '<table style="width:100%;border-collapse:collapse"><tr>'
                f'<td class="head">{job["title"]}, {job["employer"]}</td>'
                f'<td style="text-align:right">{job["dates"]}</td></tr></table>'
            )
        else:
            head = (
                f'<div class="head">{job["title"]}, {job["employer"]}</div>'
                f"<div>{job['dates']}</div>"
            )
        parts.append(f'<div class="job">{head}<ul>{bullets}</ul></div>')
    return "".join(parts)


def _one_column(cv: dict[str, Any]) -> str:
    return f"""<h1>{cv["name"]}</h1>
<div>{cv["location"]} · {cv["phone"]} · {cv["email"]}</div>
<h2>Experience</h2>{_jobs_html(cv)}
<h2>Skills</h2><div>{", ".join(cv["skills"])}</div>
<h2>Education</h2><div>{cv["education"]}</div>"""


def _sidebar(cv: dict[str, Any]) -> str:
    skills = "".join(f"<div>{s}</div>" for s in cv["skills"])
    return f"""<table style="width:100%;border-collapse:collapse"><tr>
<td style="width:30%;vertical-align:top;background:#eef;padding:8px">
<h1 style="font-size:15pt">{cv["name"]}</h1>
<div>{cv["location"]}</div><div>{cv["phone"]}</div><div>{cv["email"]}</div>
<h2>Skills</h2>{skills}
<h2>Education</h2><div>{cv["education"]}</div></td>
<td style="vertical-align:top;padding:8px 8px 8px 16px">
<h2>Experience</h2>{_jobs_html(cv)}</td></tr></table>"""


def _tricky(cv: dict[str, Any]) -> str:
    spaced = "letter-spacing:4px;text-transform:uppercase"
    cells = cv["skills"]
    rows = "".join(
        "<tr>" + "".join(f"<td>{s}</td>" for s in cells[i : i + 3]) + "</tr>"
        for i in range(0, len(cells), 3)
    )
    return f"""<h1>{cv["name"]}</h1>
<div>{cv["location"]} · {cv["phone"]} · {cv["email"]}</div>
<h2 style="{spaced}">Experience</h2>{_jobs_html(cv, dates_right=True)}
<h2 style="{spaced}">Skills</h2>
<table style="width:60%">{rows}</table>
<h2 style="{spaced}">Education</h2><div>{cv["education"]}</div>"""


LAYOUTS = {"one-column.pdf": _one_column, "sidebar.pdf": _sidebar}


def build() -> None:
    from weasyprint import HTML

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for cv in CVS:
        body = LAYOUTS.get(cv["file"], _tricky)(cv)
        html = f"<html><head><style>{BASE_CSS}</style></head><body>{body}</body></html>"
        HTML(string=html).write_pdf(OUT_DIR / cv["file"])
        print("wrote", cv["file"])


# --- scoring ---------------------------------------------------------------


def _norm(text: str) -> str:
    # Markdown marks pymupdf4llm adds, then whitespace and dash variants
    text = re.sub(r"[*_#`]", "", text).replace("\u2010", "-").replace("\u2013", "-")
    return " ".join(text.split()).lower()


def _digits(text: str | None) -> str:
    return "".join(c for c in text or "" if c.isdigit())


def _frac(hits: int, total: int) -> str:
    return f"{hits}/{total}" + (" ✓" if hits == total else "")


def _in_order(text: str, needles: list[str]) -> int:
    at, hits = 0, 0
    for needle in needles:
        found = text.find(_norm(needle), at)
        if found >= 0:
            hits += 1
            at = found
    return hits


def score_text(cv: dict[str, Any], text: str) -> dict[str, str]:
    flat = _norm(text)
    jobs: list[Job] = cv["jobs"]
    bullets = [b for j in jobs for b in j["bullets"]]
    accented = [
        w for w in re.findall(r"\w+", " ".join(_all_text(cv))) if not w.isascii()
    ]
    return {
        "Name": "✓" if _norm(cv["name"]) in flat else "✗",
        "Email": "✓" if cv["email"] in flat else "✗",
        "Phone": "✓" if _digits(cv["phone"]) in _digits(text) else "✗",
        "Headings": _frac(sum(h.lower() in flat for h in cv["headings"]), 3),
        "Jobs in order": _frac(_in_order(flat, [j["title"] for j in jobs]), len(jobs)),
        "Bullets whole": _frac(sum(_norm(b) in flat for b in bullets), len(bullets)),
        "Skills": _frac(
            sum(s.lower() in flat for s in cv["skills"]), len(cv["skills"])
        ),
        "Accents": _frac(sum(w.lower() in flat for w in accented), len(accented))
        if accented
        else "none",
    }


def _all_text(cv: dict[str, Any]) -> list[str]:
    return [cv["name"], cv["location"], cv["education"]] + [
        j["employer"] for j in cv["jobs"]
    ]


# Affinda files skills under its own names. A rename isn't a loss (we
# stopped flagging those, docs/history.md), so the long name counts.
SKILL_ALIASES = {"AWS": "amazon web services"}


def _has_skill(skill: str, skills: str) -> bool:
    return skill.lower() in skills or SKILL_ALIASES.get(skill, "\0") in skills


def score_fields(cv: dict[str, Any], parsed: ParseResponse) -> dict[str, str]:
    jobs: list[Job] = cv["jobs"]
    got = parsed.work_experience
    bullets = [b for j in jobs for b in j["bullets"]]
    parsed_bullets = {_norm(b) for w in got for b in w.bullets}
    skills = " | ".join(parsed.skills_flat).lower()
    in_order = sum(
        i < len(got)
        and _norm(job["title"]) == _norm(got[i].title or "")
        and _norm(job["employer"]) == _norm(got[i].employer or "")
        for i, job in enumerate(jobs)
    )
    accented_ok = all(
        w.lower() in _norm(" ".join(filter(None, _parsed_text(parsed))))
        for w in re.findall(r"\w+", " ".join(_all_text(cv)))
        if not w.isascii()
    )
    has_accents = any(not c.isascii() for c in " ".join(_all_text(cv)))
    return {
        "Name": "✓" if _norm(parsed.contact.name or "") == _norm(cv["name"]) else "✗",
        "Email": "✓" if (parsed.contact.email or "").lower() == cv["email"] else "✗",
        "Phone": "✓" if _digits(parsed.contact.phone) == _digits(cv["phone"]) else "✗",
        "Headings": "n/a",
        "Jobs in order": _frac(in_order, len(jobs)),
        "Bullets whole": _frac(
            sum(_norm(b) in parsed_bullets for b in bullets), len(bullets)
        ),
        "Skills": _frac(
            sum(_has_skill(s, skills) for s in cv["skills"]), len(cv["skills"])
        ),
        "Accents": ("✓" if accented_ok else "✗") if has_accents else "none",
    }


def _parsed_text(parsed: ParseResponse) -> list[str | None]:
    return (
        [parsed.contact.name, parsed.contact.location]
        + [v for w in parsed.work_experience for v in (w.employer, w.title)]
        + [v for e in parsed.education for v in (e.institution, e.line)]
    )


def _pdfplumber(content: bytes) -> str:
    import pdfplumber

    with pdfplumber.open(io.BytesIO(content)) as pdf:
        return "\n".join(page.extract_text() or "" for page in pdf.pages)


def _pymupdf4llm(path: Path) -> str:
    import pymupdf4llm  # type: ignore[import-not-found]

    return str(pymupdf4llm.to_markdown(str(path)))


async def measure() -> None:
    from app.parsing import affinda

    os.environ.setdefault("DISK_CACHE", "1")
    readers = ["Affinda (fields)", "pdfplumber", "Cvlinter reader", "pymupdf4llm"]
    sections = []
    for cv in CVS:
        path = OUT_DIR / cv["file"]
        content = path.read_bytes()
        doc = await affinda.parse_cv(content, path.name)
        scores = [
            score_fields(cv, map_resume(doc)),
            score_text(cv, _pdfplumber(content)),
            score_text(cv, extract_text(content, ".pdf").text),
            score_text(cv, _pymupdf4llm(path)),
        ]
        rows = [
            f"| {check} | " + " | ".join(s[check] for s in scores) + " |"
            for check in scores[0]
        ]
        sections.append(
            f"### [{cv['file']}](extraction/{cv['file']}): {cv['layout']}\n\n"
            f"| Check | {' | '.join(readers)} |\n"
            f"|---|{'---|' * len(readers)}\n" + "\n".join(rows)
        )
        print(f"\n{cv['file']}\n" + "\n".join(rows))
    TABLE.write_text(_page(sections))
    print("\nwrote", TABLE.relative_to(ROOT))


def _page(sections: list[str]) -> str:
    return (
        "# What four readers pull from three made-up CVs\n\n"
        "Generated by `api/scripts/extraction_table.py`. Every CV is made up, "
        "so what it really says is known. Re-run the script to reproduce.\n\n"
        "- **Affinda (fields):** the CV parser Cvlinter uses, scored on the "
        "fields it stores, like an ATS would.\n"
        "- **pdfplumber:** plain text extraction, as it comes.\n"
        "- **Cvlinter reader:** our backup reader's text: pdfplumber read "
        "column by column.\n"
        "- **pymupdf4llm:** the Markdown many AI pipelines feed a model.\n\n"
        "Text readers are scored on their text, since that is what a model "
        "reads. *Bullets whole* means each bullet appears unbroken, with "
        "nothing from another column inside it.\n\n"
        "## What it shows (2026-12-28)\n\n"
        "- **Affinda joins bullets.** 6 of 15 came out whole. It merged "
        "neighbouring bullets into one, on the plain one-column CV too, and "
        "cut wrapped ones in the sidebar. This is why Cvlinter flags bullets "
        "that were joined or cut.\n"
        "- **Reading straight across mixes a sidebar into your bullets.** "
        "Plain pdfplumber kept 1 of 5 whole on the sidebar CV. Reading each "
        "column top to bottom kept all 5.\n"
        "- **Spaced-out headings break every text reader.** "
        '"E X P E R I E N C E" came back as "E XPERIENCE" from all three. '
        'A search for "Experience" won\'t find it.\n'
        "- **Names, accents, emails, phones and skills came through "
        "everywhere.** Affinda renames some skills (AWS becomes Amazon Web "
        "Services), which we count as found.\n\n"
        "Writing this table also caught a bug in our own reader: it read the "
        "top of the sidebar CV straight across. Fixed in the same change.\n\n"
        + "\n\n".join(sections)
        + "\n"
    )


if __name__ == "__main__":
    if "--build" in sys.argv:
        build()
    else:
        asyncio.run(measure())

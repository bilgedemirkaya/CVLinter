"""One column or two (parsing/layout.py), on PDFs made here from made-up CVs.

Started 2026-12-28: our reader read a two-column page line by line across
both columns, so a sidebar skill landed inside a job bullet ("refunds for
Kafka shops"), and it couldn't tell the user the layout was two columns.
Affinda flagged a one-column CV as two columns, because its dates sit on
the right of each job line.
"""

import io

import pdfplumber
import pytest
from weasyprint import HTML

from app.parsing.layout import column_counts, page_text

CSS = (
    "<style>@page{size:A4;margin:15mm} body{font:10pt sans-serif}"
    " ul{margin:0} p{margin:2px 0}</style>"
)
HEADER = (
    "<h1 style='text-align:center'>Alex Example</h1>"
    "<p style='text-align:center'>London, UK · alex@example.com</p>"
)
BULLET = "Built a payment service in Go that handled card refunds for shops"
SKILLS = "<h3>Skills</h3>" + "".join(
    f"<p>{s}</p>"
    for s in ["Go", "Python", "Kafka", "Postgres", "AWS", "Docker", "Terraform"]
)


def _job(title: str, dates: str, bullet: str = BULLET) -> str:
    bullets = "".join(f"<li>{bullet}</li>" for _ in range(3))
    return (
        f"<p><b>{title}</b>, Acme <span style='float:right'>{dates}</span></p>"
        f"<ul>{bullets}</ul>"
    )


MAIN = "<h3>Experience</h3>" + "".join(
    _job(t, d)
    for t, d in [
        ("Software Engineer", "2021 - Present"),
        ("Backend Engineer", "2018 - 2021"),
        ("Intern", "2017 - 2018"),
    ]
)


def _pdf(body: str) -> bytes:
    return bytes(HTML(string=CSS + HEADER + body).write_pdf())


def _two(left: str, right: str, left_width: int) -> bytes:
    return _pdf(
        "<div style='display:flex;gap:24px'>"
        f"<div style='width:{left_width}%'>{left}</div>"
        f"<div style='width:{100 - left_width}%'>{right}</div></div>"
    )


def _text(content: bytes) -> str:
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        return page_text(pdf.pages[0])


@pytest.mark.parametrize(
    "content",
    [
        pytest.param(_two(SKILLS, MAIN, 28), id="sidebar on the left"),
        pytest.param(_two(MAIN, SKILLS, 70), id="sidebar on the right"),
        pytest.param(_two(MAIN, MAIN, 50), id="two even columns"),
    ],
)
def test_two_column_pages_are_found(content):
    assert column_counts(content, ".pdf") == [2]


def test_dates_on_the_right_of_each_job_line_are_not_a_column():
    """The Affinda misfire, made harder: short bullets, so nothing but the
    dates sits right of the middle of the page."""
    jobs = "".join(
        _job(f"Engineer {i}", f"{2010 + i} - {2011 + i}", "Cut costs 40%")
        for i in range(8)
    )
    assert column_counts(_pdf("<h3>Experience</h3>" + jobs + SKILLS), ".pdf") == [1]


def test_one_column_is_one_column():
    assert column_counts(_pdf(MAIN + SKILLS), ".pdf") == [1]


def test_each_column_reads_top_to_bottom_after_the_name():
    lines = _text(_two(SKILLS, MAIN, 28)).splitlines()
    assert lines[0] == "Alex Example"  # a centered name over one column
    skills = lines.index("Skills")
    assert lines[skills + 1 : skills + 4] == ["Go", "Python", "Kafka"]
    # no line holds words from both columns
    assert not any("Kafka" in line and line != "Kafka" for line in lines)
    assert all(
        "Software Engineer" not in line or "Go" not in line.split() for line in lines
    )


def test_a_one_column_page_reads_as_before():
    content = _pdf(MAIN + SKILLS)
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        assert page_text(pdf.pages[0]) == pdf.pages[0].extract_text()


def test_anything_unreadable_has_no_layout():
    assert column_counts(b"not a pdf", ".pdf") == []
    assert column_counts(b"PK\x03\x04", ".docx") == []


def test_a_sidebar_with_the_name_inside_it_is_not_read_across():
    """The name and contact lines sit in the sidebar, not above both
    columns. A split through those lines also "worked" and made them a
    header, so the first six lines read across both columns and the Skills
    heading vanished (2026-12-28, docs/extraction-table.md)."""
    skills = ["TypeScript", "React", "Next.js", "Node.js", "GraphQL", "Kafka"]
    sidebar = (
        "<h1 style='font-size:15pt'>Tomás Lindqvist</h1>"
        "<div>Stockholm, Sweden</div><div>+44 20 7946 0345</div>"
        "<div>tomas.lindqvist@example.com</div>"
        "<h3>Skills</h3>" + "".join(f"<div>{s}</div>" for s in skills)
    )
    content = bytes(
        HTML(
            string=CSS + "<table style='width:100%;border-collapse:collapse'><tr>"
            "<td style='width:30%;vertical-align:top;padding:8px'>"
            + sidebar
            + "</td><td style='vertical-align:top;padding:8px 8px 8px 16px'>"
            "<h3>Experience</h3>"
            + _job("Frontend Lead", "Jan 2021 – Present")
            + _job("Developer", "Aug 2017 – Dec 2020")
            + "</td></tr></table>"
        ).write_pdf()
    )
    text = _text(content)
    assert "Skills" in text
    assert "Experience" in text
    assert "tomas.lindqvist@example.com\n" in text + "\n"
    assert text.index("Experience") > text.index(skills[-1])

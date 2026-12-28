"""Bullets the parser joined or cut, found against the file's own lines.

Seen 2026-12-28: a made-up CV with seven clean bullets came back from the
parser as four pieces, two cut mid-sentence, and still scored 100. The
writing checks then flagged the half sentences and job match suggested
moving one to the top.
"""

from app.checks.content import detect_content
from app.checks.misread import misread_roles
from app.checks.parse_signals import detect_signals
from app.checks.score import compute_score
from app.match.cv_lines import build_cv_lines
from app.models import ParseResponse
from app.parsing.bullets import bullet_lines

FILE_TEXT = """Jordan Example
Experience
Senior Backend Engineer, Example Payments, Jan 2022 - Present
• Rebuilt the settlement service around an event log, so a failed batch
replays in minutes instead of a day.
• Responsible for the Kafka ingestion pipeline and the on-call rotation.
• Cut p99 settlement latency from 4.1s to 900ms by batching ledger writes.
Backend Engineer, Example Logistics, Mar 2019 - Dec 2021
• Built a Go service that routes 40k shipment events an hour.
• Mentored three junior engineers through their first on-call shifts.
"""

CLEAN = [
    "Rebuilt the settlement service around an event log, so a failed batch "
    "replays in minutes instead of a day.",
    "Responsible for the Kafka ingestion pipeline and the on-call rotation.",
    "Cut p99 settlement latency from 4.1s to 900ms by batching ledger writes.",
]
# what the parser returned: the first bullet cut after "event log," and the
# rest of it run together with the next two
MISREAD = [
    "Rebuilt the settlement service around an event log,",
    "so a failed batch replays in minutes instead of a day. Responsible for the "
    "Kafka ingestion pipeline and the on-call rotation. Cut p99 settlement "
    "latency from 4.1s to 900ms by batching ledger writes.",
]
SECOND_JOB = [
    "Built a Go service that routes 40k shipment events an hour.",
    "Mentored three junior engineers through their first on-call shifts.",
]


def _parsed(first_job_bullets: list[str]) -> ParseResponse:
    parsed = ParseResponse(
        contact={"name": "Jordan Example", "email": "j@example.com", "phone": "1"},
        work_experience=[
            {
                "employer": "Example Payments",
                "title": "Senior Backend Engineer",
                "start_date": "2022-01-01",
                "end_date": "Present",
                "bullets": first_job_bullets,
            },
            {
                "employer": "Example Logistics",
                "title": "Backend Engineer",
                "start_date": "2019-03-01",
                "end_date": "2021-12-01",
                "bullets": SECOND_JOB,
            },
        ],
        raw={"data": {}, "meta": {"fileBullets": bullet_lines(FILE_TEXT)}},
    )
    return parsed


def test_file_bullets_join_wrapped_lines_and_stop_at_headers():
    assert bullet_lines(FILE_TEXT) == CLEAN + SECOND_JOB


def test_too_few_bullet_glyphs_means_nothing_to_compare():
    assert bullet_lines("• one bullet only\nplain text\nmore text") == []


def test_a_clean_read_is_not_flagged():
    assert misread_roles(_parsed(CLEAN)) == {}


def test_joined_and_cut_bullets_are_flagged_and_lower_the_score():
    parsed = _parsed(MISREAD)
    assert misread_roles(parsed) == {0: (1, 1)}

    signals = detect_signals(parsed.raw, parsed)
    misread = [s for s in signals if s.rule == "misread-bullets"]
    assert [s.field_path for s in misread] == ["work_experience[0].bullets"]
    assert "Example Payments" in misread[0].message

    clean = _parsed(CLEAN)
    clean.findings = detect_signals(clean.raw, clean)
    parsed.findings = signals
    assert compute_score(parsed).overall < compute_score(clean).overall


def test_writing_checks_and_tailoring_skip_misread_lines():
    parsed = _parsed(MISREAD)
    # "Responsible for" sits inside the parser's run-on piece: judging it
    # would judge the parser's text, not the candidate's
    paths = {f.field_path for f in detect_content(parsed.raw, parsed)}
    assert not any(p.startswith("work_experience[0]") for p in paths)

    lines = build_cv_lines(parsed)
    first_job = [
        line for line in lines if line.entry and "Example Payments" in line.entry
    ]
    assert first_job and all(line.bullet is None for line in first_job)
    second_job = [
        line for line in lines if line.entry and "Example Logistics" in line.entry
    ]
    assert all(line.bullet for line in second_job)

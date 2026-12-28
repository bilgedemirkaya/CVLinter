"""Interview questions: each tied to a real CV line or a real gap."""

from app.match import questions
from app.match.cv_lines import build_cv_lines
from app.match.models import MatchedAsk
from app.match.questions import QuestionDraft, QuestionDrafts, checked_questions
from app.models import ParseResponse

JOB_POST = "Backend engineer. " + "We build payment APIs in Python and Kafka. " * 5
PYTHON_LINE = "Built payment APIs in Python serving 2M requests a day"


def _cv() -> ParseResponse:
    return ParseResponse(
        contact={"name": "Jane Doe", "email": "jane@example.com"},
        work_experience=[
            {
                "employer": "Acme",
                "title": "Engineer",
                "bullets": [PYTHON_LINE, "Ran the services on Google Cloud"],
            }
        ],
    )


def _asks(lines) -> list[MatchedAsk]:
    python = next(line for line in lines if line.text == PYTHON_LINE)
    return [
        MatchedAsk(
            ask="Python APIs",
            required=True,
            status="have",
            lines=[python],
            similar=None,
            note="",
            next_step=None,
        ),
        MatchedAsk(
            ask="Kafka",
            required=True,
            status="missing",
            lines=[],
            similar=None,
            note="",
            next_step="x",
        ),
    ]


def _draft(kind, ask, line_index=None, question="Q?"):
    return QuestionDraft(
        kind=kind,
        ask=ask,
        line_index=line_index,
        question=question,
        checking="whether it was theirs",
    )


def test_questions_point_at_real_lines_and_real_gaps():
    lines = build_cv_lines(_cv())
    table = questions._table(_asks(lines), lines)
    python_index = next(line.index for line in lines if line.text == PYTHON_LINE)
    other_index = next(line.index for line in lines if line.text != PYTHON_LINE)
    drafts = QuestionDrafts(
        questions=[
            _draft(
                "dig-in", "Python APIs", python_index, "How did you count 2M a day?"
            ),
            _draft("dig-in", "Python APIs", other_index),  # a line the ask doesn't cite
            _draft("dig-in", "Kafka", python_index),  # a gap has no line to dig into
            _draft("scenario", "Python APIs"),  # scenarios are for gaps
            _draft(
                "scenario", "Kafka", None, "Consumers lag 2 hours \u2014 what first?"
            ),
            _draft("scenario", "Go"),  # not an ask of this job
        ]
    )
    kept = checked_questions(drafts, table, lines)
    assert [(q.kind, q.ask) for q in kept] == [
        ("dig-in", "Python APIs"),
        ("scenario", "Kafka"),
    ]
    assert kept[0].line is not None and kept[0].line.text == PYTHON_LINE
    assert "\u2014" not in kept[1].question  # no em dashes reach the user


def test_a_line_the_client_made_up_is_not_cited():
    lines = build_cv_lines(_cv())
    asks = _asks(lines)
    asks[0].lines[0] = asks[0].lines[0].model_copy(update={"text": "Invented line"})
    assert questions._table(asks, lines)[0]["line_indices"] == []


def test_questions_endpoint(client, monkeypatch):
    monkeypatch.setenv("DISK_CACHE", "")
    lines = build_cv_lines(_cv())
    python_index = next(line.index for line in lines if line.text == PYTHON_LINE)
    seen = {}

    async def fake(**kw):
        seen.update(kw)
        return QuestionDrafts(questions=[_draft("dig-in", "Python APIs", python_index)])

    monkeypatch.setattr(questions, "ask_claude", fake)
    body = {
        "jd_text": JOB_POST,
        "result": _cv().model_dump(),
        "asks": [a.model_dump() for a in _asks(lines)],
        "profile": {"level": "senior", "role": None},
    }
    response = client.post("/match/questions", json=body)
    assert response.status_code == 200
    got = response.json()["questions"]
    assert len(got) == 1 and got[0]["line"]["text"] == PYTHON_LINE
    assert '"level": "senior"' in seen["content"]


def test_questions_need_a_match_first(client):
    body = {"jd_text": JOB_POST, "result": _cv().model_dump(), "asks": []}
    assert client.post("/match/questions", json=body).status_code == 400

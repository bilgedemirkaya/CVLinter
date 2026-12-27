"""The "this is wrong" button: a rule id and the reader, nothing else."""

import logging


def test_a_flag_logs_the_rule_and_reader_only(client, caplog):
    with caplog.at_level(logging.INFO, logger="cvlinter.telemetry"):
        r = client.post("/flag", json={"rule": "weak-opener", "reader": "own"})
    assert r.status_code == 204
    assert "flag_metrics rule=weak-opener reader=own" in caplog.text


def test_an_unknown_rule_is_refused(client):
    r = client.post("/flag", json={"rule": "not-a-rule", "reader": "affinda"})
    assert r.status_code == 400


def test_extra_fields_are_not_logged(client, caplog):
    """A client can't smuggle CV text into the log through the flag."""
    with caplog.at_level(logging.INFO, logger="cvlinter.telemetry"):
        client.post(
            "/flag",
            json={"rule": "weak-opener", "reader": "affinda", "text": "Jane Doe"},
        )
    assert "Jane Doe" not in caplog.text


def test_an_unknown_reader_is_refused(client):
    r = client.post("/flag", json={"rule": "weak-opener", "reader": "someone"})
    assert r.status_code == 422

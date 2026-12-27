"""The daily ceiling on what job match and the AI writing checks spend."""

from datetime import date
from types import SimpleNamespace

from app import spend


def _usage(input_tokens: int, output_tokens: int) -> SimpleNamespace:
    return SimpleNamespace(input_tokens=input_tokens, output_tokens=output_tokens)


def test_cost_is_worked_out_from_the_token_counts():
    spend.record_spend(_usage(1_000_000, 1_000_000))
    assert round(spend.spent_today(), 6) == round(
        spend.INPUT_USD_PER_MILLION + spend.OUTPUT_USD_PER_MILLION, 6
    )


def test_the_budget_runs_out_at_the_ceiling(monkeypatch):
    monkeypatch.setattr(spend, "DAILY_LIMIT_USD", 0.01)
    assert spend.ai_budget_left()
    spend.record_spend(_usage(0, 20_000))  # $0.01 of output
    assert not spend.ai_budget_left()


def test_a_new_day_starts_from_zero(monkeypatch):
    monkeypatch.setattr(spend, "_spent", (date(2026, 1, 1), 99.0))
    assert spend.spent_today() == 0.0
    assert spend.ai_budget_left()


def test_a_response_without_usage_costs_nothing():
    spend.record_spend(None)
    assert spend.spent_today() == 0.0

"""A daily ceiling on what the optional AI calls spend.

Job match and the AI writing checks share one Anthropic key with the backup
reader. If a busy day emptied the budget, uploads would fail too. So those
two stop for the day once they have spent the ceiling. The backup reader's
calls count toward the day's total, but it is never stopped: it is what
keeps uploads working.

The cost is worked out from each response's token counts at Haiku 5.5's
price. In memory: it resets on restart and at midnight UTC, which is fine
for a guard whose job is to stop a runaway day. Each server machine counts
its own spend, so the limit is per machine (fly.toml splits the budget).
"""

import logging
import os
import threading
from datetime import UTC, date, datetime
from typing import Any

logger = logging.getLogger("cvlinter.spend")

DAILY_LIMIT_USD = float(os.environ.get("AI_DAILY_LIMIT_USD", "5"))

# Haiku 5.5, US dollars per million tokens. Thinking is billed as output
# and is already inside output_tokens.
INPUT_USD_PER_MILLION = 0.10
OUTPUT_USD_PER_MILLION = 0.50

_lock = threading.Lock()
_spent: tuple[date, float] = (date.min, 0.0)


def _today() -> date:
    return datetime.now(UTC).date()


def spent_today() -> float:
    day, spent = _spent
    return spent if day == _today() else 0.0


def ai_budget_left() -> bool:
    return spent_today() < DAILY_LIMIT_USD


def record_spend(usage: Any) -> None:
    """Add one response's cost. Never raises: a missing field costs nothing."""
    global _spent
    try:
        cost = (
            usage.input_tokens * INPUT_USD_PER_MILLION
            + usage.output_tokens * OUTPUT_USD_PER_MILLION
        ) / 1_000_000
    except (AttributeError, TypeError):
        return
    with _lock:
        total = spent_today() + cost
        _spent = (_today(), total)
    if total >= DAILY_LIMIT_USD:
        logger.warning("ai daily limit of $%.2f reached", DAILY_LIMIT_USD)

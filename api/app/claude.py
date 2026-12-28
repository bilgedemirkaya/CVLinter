"""The one way this API calls Claude.

Every AI feature (the backup reader, the AI writing checks, job match) asks
Haiku for a structured answer. This holds the parts they share: the model,
a real timeout that cancels the request instead of leaving a thread running,
one retry, counting the day's spend, and an error that is safe to log.
"""

from typing import Literal

import anthropic
from pydantic import BaseModel

from app.spend import record_spend

MODEL = "claude-haiku-5-5"
MAX_TOKENS = 16000  # thinking counts toward it


class ClaudeError(Exception):
    """The call failed. The message names only the error type or stop reason,
    never the request or the model's output, which can hold CV text."""


async def ask_claude[Answer: BaseModel](
    *,
    system: str,
    content: str,
    answer: type[Answer],
    effort: Literal["medium", "high"],
    timeout: float,
) -> Answer:
    client = anthropic.AsyncAnthropic(timeout=timeout, max_retries=1)
    try:
        response = await client.messages.parse(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            output_config={"effort": effort},
            system=system,
            messages=[{"role": "user", "content": content}],
            output_format=answer,
        )
    except Exception as exc:
        # str(exc) can quote the model's output (a validation error does),
        # so only the type travels on
        raise ClaudeError(type(exc).__name__) from None
    record_spend(response.usage)
    if response.parsed_output is None:
        raise ClaudeError(f"no parsed output (stop_reason={response.stop_reason})")
    return response.parsed_output

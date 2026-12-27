"""Contact form delivery: send one feedback message as email.

The only feature that takes text a user typed about themselves and sends it
somewhere, so it stays deliberately thin:

- Nothing is stored. The message is relayed and forgotten; there is no
  database and no queue.
- The message body is never logged. Telemetry records that a message was
  sent and how long it took, never its content (same rule as CV content).
- Unconfigured is a first-class state: without RESEND_API_KEY the endpoint
  reports honestly and the UI points at the mail link instead. No silent
  drop, which would be a fake success state.

Disclosed on /privacy, which lists every service that receives user data.
"""

import logging
import os

import httpx
from pydantic import BaseModel

logger = logging.getLogger("cvlinter.feedback")

SEND_TIMEOUT_SECONDS = 15.0
RESEND_ENDPOINT = "https://api.resend.com/emails"
# Resend's shared sender works without domain verification, which keeps the
# form working before cvlinter.com's DNS is set up for mail.
DEFAULT_FROM = "Cvlinter feedback <onboarding@resend.dev>"
DEFAULT_TO = "bilgedemirkaya07@gmail.com"


class FeedbackError(Exception):
    """Delivery failed; the caller reports it and offers the mail link."""


class FeedbackSent(BaseModel):
    sent: bool


def feedback_enabled() -> bool:
    return bool(os.environ.get("RESEND_API_KEY"))


async def send_feedback(name: str, email: str, message: str) -> None:
    """Relay one message. Raises FeedbackError on anything the user should
    hear about."""
    api_key = os.environ.get("RESEND_API_KEY")
    if not api_key:
        raise FeedbackError(
            "The contact form isn't configured on this server. "
            "Mail us directly instead."
        )

    payload = {
        "from": os.environ.get("FEEDBACK_FROM", DEFAULT_FROM),
        "to": [os.environ.get("FEEDBACK_TO", DEFAULT_TO)],
        "reply_to": email,
        "subject": f"Cvlinter feedback from {name}",
        "text": f"From: {name} <{email}>\n\n{message}\n",
    }
    try:
        async with httpx.AsyncClient(timeout=SEND_TIMEOUT_SECONDS) as client:
            response = await client.post(
                RESEND_ENDPOINT,
                headers={"Authorization": f"Bearer {api_key}"},
                json=payload,
            )
    except httpx.HTTPError as exc:
        # no message content in the log line
        logger.warning("feedback transport failed: %s", type(exc).__name__)
        raise FeedbackError(
            "The message couldn't be sent. Mail us directly instead."
        ) from exc

    if response.status_code >= 400:
        logger.warning("feedback rejected: status=%s", response.status_code)
        raise FeedbackError("The message couldn't be sent. Mail us directly instead.")

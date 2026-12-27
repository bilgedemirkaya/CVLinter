"""Per-IP request ceilings, one bucket per cost. Parses spend Affinda
credits, matches spend LLM tokens, feedback relays mail outward. In memory:
it resets on restart, which is fine for a courtesy limit.

Each route declares its bucket: dependencies=[Depends(rate_limit("parse"))].
"""

import os
import time
from collections import defaultdict, deque
from collections.abc import Callable

from fastapi import HTTPException, Request

RATE_WINDOW_SECONDS = 3600


def _per_hour(name: str, default: int) -> int:
    return int(os.environ.get(name, str(default)))


# requests per hour per IP, and the word the 429 message uses
LIMITS: dict[str, int] = {
    "parse": _per_hour("PARSE_RATE_LIMIT_PER_HOUR", 20),
    "export": _per_hour("EXPORT_RATE_LIMIT_PER_HOUR", 30),
    # refetched on every edit; renders layout but writes no PDF
    "preview": _per_hour("PREVIEW_RATE_LIMIT_PER_HOUR", 240),
    # string checks on one line, fired per inline rewrite and per answer
    "check": _per_hour("LINE_LINT_RATE_LIMIT_PER_HOUR", 600),
    # each match is a paid model call
    "match": _per_hour("MATCH_RATE_LIMIT_PER_HOUR", 30),
    # one log line each, no text: generous, just stops a script
    "flag": _per_hour("FLAG_RATE_LIMIT_PER_HOUR", 60),
    # deliberately tight: this one relays a message outward, the spam surface
    "feedback": _per_hour("FEEDBACK_RATE_LIMIT_PER_HOUR", 5),
}
_NOUNS = {
    "parse": "parses",
    "export": "exports",
    "preview": "previews",
    "check": "checks",
    "match": "matches",
    "flag": "reports",
    "feedback": "messages",
}

# bucket -> client IP -> times of recent requests
_times: dict[str, dict[str, deque[float]]] = defaultdict(lambda: defaultdict(deque))


def rate_limit(bucket: str) -> Callable[[Request], None]:
    """A route dependency that refuses the request past the bucket's ceiling."""

    def check(request: Request) -> None:
        take_slot(bucket, client_ip(request))

    return check


def client_ip(request: Request) -> str:
    # Behind Fly's proxy request.client.host is the proxy, not the user, so
    # every user would share one bucket. Fly-Client-IP is set by the edge;
    # X-Forwarded-For's first hop covers other proxies.
    fly_ip = request.headers.get("fly-client-ip")
    if fly_ip:
        return fly_ip
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def take_slot(bucket: str, ip: str) -> None:
    times = _times[bucket]
    now = time.monotonic()
    # evict idle clients so the map can't grow without bound
    for idle in [
        other
        for other, window in times.items()
        if not window or now - window[-1] > RATE_WINDOW_SECONDS
    ]:
        del times[idle]

    window = times[ip]
    while window and now - window[0] > RATE_WINDOW_SECONDS:
        window.popleft()
    limit = LIMITS[bucket]
    if len(window) >= limit:
        raise HTTPException(
            status_code=429,
            detail=f"That's {limit} {_NOUNS[bucket]} in an hour, the ceiling. "
            "It resets on its own; try again in a while.",
        )
    window.append(now)

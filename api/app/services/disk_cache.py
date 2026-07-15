"""Whether services may cache to disk.

The disk caches (Affinda parses, LLM lint, JD matches) exist to save credits
and tokens during local development. In production they would contradict the
/methodology promise that CVs are parsed in memory and discarded — so disk
caching is OFF unless explicitly enabled, and the deployed API never sets it.
Bounded in-memory caches still apply everywhere.
"""

import os


def disk_cache_enabled() -> bool:
    return os.environ.get("DISK_CACHE", "").lower() in ("1", "true", "yes")

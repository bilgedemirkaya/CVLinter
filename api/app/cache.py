"""One cache for every paid call: Affinda parses, the own parser, the LLM
lint and job matches.

Each kind keeps a few recent results in memory. Disk caching exists to save
credits and tokens during local development; in production it would break
the /privacy promise that CVs are read in memory and discarded, so it's OFF
unless DISK_CACHE is set, and the deployed API never sets it.
"""

import hashlib
import json
import logging
import os
from pathlib import Path
from typing import Any

logger = logging.getLogger("cvlinter.cache")

MEMORY_ENTRIES = 8

_memory: dict[str, dict[str, Any]] = {}


def disk_cache_enabled() -> bool:
    return os.environ.get("DISK_CACHE", "").lower() in ("1", "true", "yes")


def cache_key(*parts: Any) -> str:
    """A stable hash of everything that changes the answer: the input, the
    prompt version, the model. Bytes are hashed as they are."""
    digest = hashlib.sha256()
    for part in parts:
        digest.update(
            part
            if isinstance(part, bytes)
            else json.dumps(part, sort_keys=True).encode()
        )
    return digest.hexdigest()


def _path(kind: str, key: str) -> Path:
    # Affinda parses sit at the top of the folder, as they always have, so
    # existing local caches keep working.
    root = Path(os.environ.get("PARSE_CACHE_DIR", ".cache"))
    return (root / kind if kind != "affinda" else root) / f"{key}.json"


def cached(kind: str, key: str) -> Any | None:
    """The stored result, or None. A broken disk entry counts as a miss."""
    if (hit := _memory.setdefault(kind, {}).get(key)) is not None:
        return hit
    if not disk_cache_enabled():
        return None
    path = _path(kind, key)
    if not path.exists():
        return None
    try:
        value = json.loads(path.read_text())
    except (OSError, ValueError):
        logger.exception("%s cache read failed", kind)
        return None
    _remember(kind, key, value)
    return value


def store(kind: str, key: str, value: Any) -> None:
    """Keep a JSON-able result in memory, and on disk when that's enabled."""
    _remember(kind, key, value)
    if not disk_cache_enabled():
        return
    path = _path(kind, key)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value))
    except OSError:
        pass  # a read-only filesystem shouldn't break the request


def _remember(kind: str, key: str, value: Any) -> None:
    entries = _memory.setdefault(kind, {})
    while len(entries) >= MEMORY_ENTRIES:
        # dicts iterate in insertion order: evict the oldest entry
        del entries[next(iter(entries))]
    entries[key] = value

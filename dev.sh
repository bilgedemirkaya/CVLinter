#!/usr/bin/env bash
# Run the whole stack locally: api (FastAPI, :8001) + web (Next.js, :3000).
# Ctrl-C stops both. Secrets come from the repo-root .env (autoloaded by api).
set -euo pipefail

cd "$(dirname "$0")"

for port in 8001 3000; do
  if lsof -nP -iTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
    echo "port $port is already in use — stop whatever holds it and rerun." >&2
    lsof -nP -iTCP:"$port" -sTCP:LISTEN | tail -n +2 >&2
    exit 1
  fi
done

# WeasyPrint needs Homebrew's Pango; macOS doesn't search /opt/homebrew/lib
# by default. Harmless elsewhere.
export DYLD_FALLBACK_LIBRARY_PATH="/opt/homebrew/lib${DYLD_FALLBACK_LIBRARY_PATH:+:$DYLD_FALLBACK_LIBRARY_PATH}"

# one process group; killing it tears down both servers and their children
trap 'kill 0' INT TERM EXIT

(cd api && exec uv run uvicorn main:app --reload --port 8001) \
  2>&1 | sed -l -e 's/^/[api] /' &

(cd web && exec pnpm dev) \
  2>&1 | sed -l -e 's/^/[web] /' &

echo "[dev] api → http://localhost:8001   web → http://localhost:3000   (Ctrl-C stops both)"
wait

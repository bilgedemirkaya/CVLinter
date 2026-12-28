#!/usr/bin/env bash
# The quality gate: every check CI runs, in one command. Run it before
# opening a pull request. Usage: ./check.sh [api|web] (default: both)
set -euo pipefail

cd "$(dirname "$0")"
part="${1:-all}"

# WeasyPrint needs Homebrew's Pango; macOS doesn't search /opt/homebrew/lib
# by default. Harmless elsewhere.
export DYLD_FALLBACK_LIBRARY_PATH="/opt/homebrew/lib${DYLD_FALLBACK_LIBRARY_PATH:+:$DYLD_FALLBACK_LIBRARY_PATH}"

if [[ "$part" == all || "$part" == api ]]; then
  echo "== api"
  # the files the web reads from the API's rule catalog must be current:
  # regenerating them must change nothing
  before=$(cat web/src/data/rules.json web/src/data/sample-report.json | shasum)
  (
    cd api
    uv run pytest -q
    uv run ruff check .
    uv run ruff format --check .
    uv run mypy
    uv run python scripts/build_rule_catalog.py >/dev/null
    uv run python scripts/build_sample_report.py >/dev/null
  )
  after=$(cat web/src/data/rules.json web/src/data/sample-report.json | shasum)
  if [[ "$before" != "$after" ]]; then
    echo "web/src/data was stale and has been regenerated: review and commit it" >&2
    exit 1
  fi
fi

if [[ "$part" == all || "$part" == web ]]; then
  echo "== web"
  (
    cd web
    pnpm exec tsc --noEmit
    pnpm exec eslint .
    pnpm exec prettier --check src
    pnpm exec vitest run
  )
fi

echo "all checks passed"

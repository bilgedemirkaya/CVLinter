# Cvlinter

Transparent, tech-specific CV check for software engineers — "ESLint for your CV".

Upload a CV and see exactly what an ATS extracts from it: mis-parses highlighted, a transparent parse score with per-section grades, and code-review-style content lint. No AI rewriting, no black-box numbers, no gamification. The full scoring method is public at `/methodology`.

## Structure

```
web/   Next.js 15 frontend (Vercel)
api/   FastAPI backend (Fly.io) — parsing, detection, scoring, lint
```

Project context and engineering standards live in [CLAUDE.md](CLAUDE.md); the phase plan in [ROADMAP.md](ROADMAP.md); UI rules in [STYLING_GUIDE.md](STYLING_GUIDE.md).

## Running locally

Secrets live in a repo-root `.env` (see [api/.env.example](api/.env.example)). You need an [Affinda](https://affinda.com) API key; `ANTHROPIC_API_KEY` enables the JD match and fix flow, plus (with `CONTENT_LLM=true`) the LLM lint lane.

One command runs the whole stack (api on :8001, web on :3000; Ctrl-C stops both):

```sh
./dev.sh
```

First-time setup, or to run the servers individually:

```sh
# API (port 8001)
cd api
uv sync
uv run uvicorn main:app --reload --port 8001

# Web (port 3000)
cd web
pnpm install
pnpm dev
```

## Quality gate

Nothing lands red:

```sh
# api
cd api && uv run pytest && uv run ruff check . && uv run ruff format --check . && uv run mypy

# web
cd web && pnpm exec tsc --noEmit && pnpm exec eslint .
```

Tests run fully offline — external APIs are stubbed, and corpus fixtures containing real CVs are gitignored (tests that need one skip when it's absent).

## Privacy

CVs are PII. Parses are cached locally in `api/.cache/` for development only — the directory is gitignored and excluded from deploy images. Telemetry is one log line of rule counts per parse; never CV content.

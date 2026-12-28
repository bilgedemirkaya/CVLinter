# CLAUDE.md

Context for Claude Code working in the Cvlinter repo. Read this before writing code.

## What we're building

Cvlinter is a transparent, tech-specific CV check tool for software engineers. The mental model is **"ESLint for your CV"** — component-level feedback on real work, code-review style, no gamification.

It is NOT another resume builder. We don't rewrite CVs with AI. We show engineers exactly what an ATS extracts from their CV, score parseability transparently, and lint content in their own voice.

## Why we're building it

The popular resume tools (Jobscan, Resume.io, Teal) push exact-keyword stuffing and aggressive AI rewriting — tactics that now actively hurt candidates as recruiter-side AI gets better at flagging inflated, AI-generated CVs. There's an opening for a tool that's honest, transparent, and calibrated for engineers. Built by an engineer and a working tech recruiter.

## Where we are (product phase — no longer a one-day demo)

The demo phase is over. This is a standalone product that will have real users soon. Shipped and live:

- Parser preview: upload → Affinda parse → side-by-side view with mis-parse highlighting
- Parse score v2 with per-section scores, explained on the public /guide page
- Content lint: deterministic rules + LLM-assisted classification (Haiku, behind `CONTENT_LLM`), findings tally — never a content score
- Anonymous telemetry (rule counts only, never CV content)
- Job match (rebuilt 2026-12-24): paste a job post, get a table of what it asks for in four groups (you have it / close match / listed, not shown / not in your CV), each backed by the candidate's own lines and checked in code, plus a next step (something to do, never something to write) for each gap. docs/history.md Phase 3.
- Level and target-role questions, asked while the CV parses; only the rules in `profile_lint.py` read them
- Pay check (2026-12-26): a rough "what you could ask for next" range from survey data, computed in the browser only. docs/history.md 6f.
- Report layout (2026-12-27): the pay range first and biggest, then a one-line read score (details on demand; reading problems are flagged on the CV itself), then the CV, opening in its problems view, with a "match a role" button that opens job match beside it. Job match leads with how many asks the CV shows (a 0-10 estimate behind "details"), the post's own pay, and tailoring that only moves, cuts or opens the user's own lines. docs/history.md 6i-6k.
- Deployed: web on Vercel, api on Fly.io

See ROADMAP.md for open work and docs/history.md for what shipped and why. The bar now is production quality: code someone else could maintain, changes that keep the gate green, no regressions for real users.

**Still needs a conversation before building:** authentication/accounts, database persistence, payments. **Never build:** an AI rewrite flow — see principle 2.

## Core principles (locked)

1. **Transparency over precision.** Every score is component-broken-down and explainable; the public explanation (the /guide page, which absorbed the old /methodology page on 2026-08-02) changes in the same release as the scoring code. No black-box numbers, and no content-quality score ever — findings tally only.
2. **Authenticity over rewriting.** We never auto-rewrite a user's CV with AI. The LLM lint classifies; its output schema has no field a rewrite could travel in. Later features ask users what they meant and help them tighten their own words.
3. **Tech-specific only.** For software engineers applying to tech roles. Don't generalize to other fields.
4. **No gamification.** No badges, streaks, points, confetti. Engineers find it condescending.
5. **Plain English over fancy words.** If reaching for a fancy term, check whether plain English does the job. It almost always does.

## Tech stack

- **Frontend:** Next.js 15 (App Router) + TypeScript + Tailwind CSS. pnpm.
- **Backend:** Python 3.12 + FastAPI + Pydantic v2. uv for packages.
- **Parsing:** Affinda API, EU region in production (set by `AFFINDA_BASE_URL`), with our own reader as the backup.
- **LLM:** Anthropic Claude API. Route by cost: Haiku (`claude-haiku-5-5`) for high-volume classification; larger models only with a reason.
- **DB/Auth (later):** Supabase (Postgres + pgvector + Auth). Use Supabase locally too, NOT SQLite — dev/prod parity matters.
- **Embeddings (later):** OpenAI text-embedding-3-small.
- **Streaming (later):** Server-Sent Events, NOT WebSocket.

## Repo structure

```
/
├── web/          # Next.js frontend (Vercel)
└── api/          # FastAPI backend (Fly.io)
    ├── main.py       # app setup only
    ├── app/          # models.py, rules.py (the rule catalog), cache.py
    │   ├── routes/   # HTTP endpoints and per-IP rate limits
    │   ├── parsing/  # Affinda, our own reader, mapping to ParseResponse
    │   ├── checks/   # parse signals, content lint, LLM lint, profile, score
    │   ├── export/   # the one PDF template: style, edits, document, render
    │   └── match/    # job match: prompt, models, CV lines, facts, tailoring
    ├── tests/        # offline, fixture-driven
    ├── scripts/      # corpus tooling (report_signals, save_fixture)
    └── .cache/       # local parse/LLM cache — PII, never committed or shipped
```

Two folders, two dev servers. Restructure only when there's a reason to.

## Engineering standards

### Quality gate

Nothing lands red. Before finishing any change:

- `./check.sh` from the repo root runs everything CI runs (`./check.sh api`
  or `./check.sh web` for one half). On macOS, `brew install pango` once
  per machine; the script sets the library path WeasyPrint needs.
- CI also runs `next build`; never run it locally while a dev server is up.

### Adding or changing a rule

`api/app/rules.py` is the only place a check is described. Adding a rule
means adding a catalog entry (id, lane, why it matters, a before/after fix
pattern, a priority) — a finding whose rule isn't catalogued fails the
tests, because it would reach the user with no fix to show. After any
catalog change, regenerate the public list:
`uv run python scripts/build_rule_catalog.py` (writes
`web/src/data/rules.json`, which /guide renders) and
`uv run python scripts/build_sample_report.py`.

### No speculative code

- Only implement functionality that has a concrete, current use case. Never add code "for the future" or "just in case".
- No config options, parameters, props, abstractions, or checks that no current caller needs. If a branch can never vary given existing types or data, delete it.
- Extract shared code only when duplication exists **now**. When a future need becomes real, add the code then.

### Code quality

- Single responsibility: functions do one thing; modules are scoped to one area; components have one clear purpose.
- Fail fast with guard clauses; avoid deep nesting; keep functions small; use descriptive names.
- Prefer pure functions; return new objects instead of mutating; shared constants over magic values.
- Shared helpers are exported deliberately with public names — no importing another module's `_private` members.

### Errors and degradation

- A parse request must never crash: every detector is defensive against missing/renamed Affinda fields.
- Optional layers (LLM lint) degrade gracefully — log and continue with deterministic findings; never let an enhancement break the core flow.
- Report failures honestly in the UI; no fake success states.

### Privacy and security

- CVs are PII. Disk caching is opt-in via `DISK_CACHE` (dev only — never set in production, which stays memory-only per the /privacy promise); `.cache/` and `fixtures/` stay out of git and Docker images.
- Telemetry logs rule counts only, never CV content (pinned by test).
- Secrets live in env vars only (root `.env` locally, Fly/Vercel settings in prod) — never in code, fixtures, or committed files.
- Validate uploads (type, size) before spending parser credits on them.

### Performance

- Server Components by default; ship client JS only where interaction demands it (`"use client"` explicit).
- All backend I/O is async; one batched LLM call per CV, cached by content hash + prompt version.
- Caching is deliberate and versioned: Affinda parses and LLM results are cached to disk; anything that changes interpretation bumps the cache key.

### Testing

- Tests run offline: external APIs are monkeypatched; a test that touches a live API is a bug.
- Fixture-driven development: real CVs drive detection tuning via `scripts/report_signals.py`; save credits, prefer cache.
- Every behavioral guard added after a live misfire gets a regression test naming the misfire.

## Aesthetic (when building UI)

Refer to STYLING_GUIDE.md.

### UI copy rules (locked)

- No em dashes anywhere a user can see: UI strings, error messages, the PDF
  export, and LLM-generated text (instruct the models). Use a period, comma,
  or colon instead.
- As little text as possible, but clear. Cut preambles, restatements, and
  any cleverness that needs a second read.
- It must not read as AI-written. No rhetorical triples, no
  "genuinely/honestly" filler, no self-narration. Plain sentences a person
  would type.

## Code conventions

- **Python:** ruff for lint/format, mypy for types. Pydantic for all data models (not dataclasses). Async for I/O.
- **TypeScript:** Prettier + ESLint. Tailwind utilities, minimal custom CSS. Server Components by default; mark `"use client"` explicitly.
- Name functions after what they do (`parse_cv`, not `CVParser` where a function suffices).

## Workflow

After finishing a request, go back over the diff as a reviewer: find gaps and bugs and fix them before calling the request done.

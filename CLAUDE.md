# CLAUDE.md

Context for Claude Code working in the Cvlinter repo. Read this before writing code.

## What we're building

Cvlinter is a transparent, tech-specific CV check tool for software engineers. The mental model is **"ESLint for your CV"** — component-level feedback on real work, code-review style, no gamification.

It is NOT another resume builder. We don't rewrite CVs with AI. We show engineers exactly what an ATS extracts from their CV, score it transparently across a few dimensions, and help them fix issues in their own voice.

## Why we're building it

The popular resume tools (Jobscan, Resume.io, Teal) push exact-keyword stuffing and aggressive AI rewriting — tactics that now actively hurt candidates as recruiter-side AI gets better at flagging inflated, AI-generated CVs. There's an opening for a tool that's honest, transparent, and calibrated for engineers. Built by an engineer and a working tech recruiter.

## Current scope (this is a fresh build — start small)

We are building ONE thing first: the **parser preview demo**.

Upload a CV -> show what the ATS actually extracts -> highlight mis-parses (e.g. "Stripe parsed as your job title"). This is the killer demo and the first shareable artifact. Everything else comes later.

**In scope right now:**
- File upload (PDF/DOCX)
- CV parsing via Affinda API
- Side-by-side UI: original CV vs. structured extraction, with mis-parses highlighted

**Explicitly NOT in scope right now (do not build these yet):**
- Authentication / accounts
- Database / persistence (in-memory is fine)
- Scoring logic of any kind
- Job description matching
- The bullet revision / rewrite flow
- Multiple CV templates
- Marketing/landing pages
- Docker, CI/CD, monorepo tooling

If asked to build anything in the "not in scope" list, flag it and confirm before proceeding. We're deliberately keeping today's surface tiny.

## Core principles (these hold even as scope grows)

1. **Transparency over precision.** Every score (later) is component-broken-down and explainable. No black-box numbers. For now: the parser preview shows the *actual* extracted data, not a summary of it.
2. **Authenticity over rewriting.** We never auto-rewrite a user's CV with AI. Later features ask users what they meant and help them tighten their own words.
3. **Tech-specific only.** For software engineers applying to tech roles. Don't generalize to other fields.
4. **No gamification.** No badges, streaks, points, confetti. Engineers find it condescending.
5. **Plain English over fancy words.** If reaching for a fancy term, check whether plain English does the job. It almost always does.

## Tech stack

- **Frontend:** Next.js 15 (App Router) + TypeScript + Tailwind CSS. pnpm.
- **Backend:** Python 3.12 + FastAPI + Pydantic v2. uv for packages.
- **Parsing:** Affinda API.
- **LLM (later, not today):** Anthropic Claude API. Models: claude-opus-4-7, claude-sonnet-4-6, claude-haiku-4-5-20251001. Route by cost — Haiku for high-volume simple tasks.
- **DB/Auth (later, not today):** Supabase (Postgres + pgvector + Auth). Use Supabase locally too, NOT SQLite — dev/prod parity matters.
- **Embeddings (later):** OpenAI text-embedding-3-small.
- **Streaming (later):** Server-Sent Events, NOT WebSocket.

## Repo structure (keep it simple today)

```
/
├── web/          # Next.js frontend
└── api/          # FastAPI backend
```

Two folders, two dev servers. No monorepo tooling, no Docker today. We'll restructure when there's a reason to.

## Aesthetic (when building UI)

Refer to STYLING_GUIDE.md file.

## Code conventions

- **Python:** ruff for lint/format, mypy for types. Pydantic for all data models (not dataclasses). Async for I/O.
- **TypeScript:** Prettier + ESLint. Tailwind utilities, minimal custom CSS. Server Components by default; mark "use client" explicitly.
- Name functions after what they do (parse_cv, not CVParser where a function suffices).

## Working style for today

This is a focused one-day build. The goal is a working parser-preview demo, not a complete product. Prioritize:
1. Getting the Affinda integration working (riskiest unknown — validate first)
2. A clean upload -> parse -> display flow
3. The mis-parse highlighting that makes the demo pop

Prefer working code over perfect abstractions today. We can refactor once the demo works. But don't take shortcuts that violate the core principles above.
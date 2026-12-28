# Cvlinter Roadmap

The mental model stays fixed: **ESLint for your CV**. Transparent, tech-specific,
no auto-rewriting, no gamification. This file holds open work only; what
shipped, and why, is in [docs/history.md](docs/history.md).

---

## Open

- **API domain.** `api.cvlinter.com` needs its two DNS records in Vercel
  (A `66.241.125.113`, AAAA `2a09:8280:1::149:3886:0`). The site calls
  `cvlinter-api.fly.dev` directly until then.
- **Education details after a bullet** (a GPA, coursework) are still left
  out of the export. Showing them needs `apply_fixes` to cover education.
- **A real two-column CV in the test set.** The backup reader's column
  reading is tested on made-up PDFs only.
- **What makes a CV read well for AI screeners.** We tell users reading
  matters and show the plain text; we don't yet know what helps a CV
  under a pure AI read, and say so on /guide. Test with made-up CVs before
  claiming anything.
- **Public extraction table** for the launch write-up: what Affinda,
  pdfplumber and pymupdf4llm pull from a few made-up CVs. Needs a few
  Affinda credits and pymupdf4llm as a script-only dependency.
- **Bring your own Anthropic key**, only if usage outgrows the daily AI
  cap. The key would pass through our server, so it needs a careful
  privacy story first; self-hosting already covers heavy users.
- **Latest title in job match.** Recruiter tools often filter on the most
  recent job title. The "title points at a different role" check covers
  part of this; job match could say it outright.
- **JD evidence strengthener (4c).** On a "listed" or "missing" ask, ask
  what the user has actually done that shows it, and help them tighten
  their own answer. Never a "tailor to this job" button, and never words
  they didn't give.
- **Generated API types.** The web's types mirror the API's models by
  hand. Generate them from the API the first time the two drift.
- **Slimmer request bodies.** The browser sends Affinda's full response back
  on every export and match. Trimming it to what the code reads would cut
  request size.

## Infrastructure (pulled in only when a phase demands it)

| Trigger | Add |
|---|---|
| Users want results to persist / history | Supabase (Postgres + Auth), local Supabase for dev parity |
| JD matching needs embeddings (persistent corpus or per-match cost bites) | pgvector on that same Postgres |
| First real deploy | minimal CI (lint + tests), Docker only if the host requires it |
| Credit costs bite | parse-result cache in Postgres keyed by file hash (replaces in-memory) |

## Non-goals (still)

Resume builder (template galleries, design tooling: the single fixed
ATS-safe export is deliberately not this), Affinda recruitment
features (Resume Summary, ATS validation, redaction), gamification, general
non-tech CVs, auto-rewriting (suggestions compose only from the user's own
words and require approval).

## Open questions

- Affinda unit economics at public-demo traffic — when does a rate limit or
  waitlist become necessary?
- ~~Is the parse score one number or per-section grades?~~ Decided
  2026-08-01: plain numbers only, overall and per section. Letter grades
  added a second scale without adding information and were dropped from the
  UI (the API still computes them for telemetry continuity).
- When JD matching returns, do we need our own skill taxonomy to fix cases
  the EMSI normalization gets wrong (Vercel → Linux Kernel)?

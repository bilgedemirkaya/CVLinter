# Cvlinter Roadmap

The mental model stays fixed: **ESLint for your CV**. Transparent, tech-specific,
no auto-rewriting, no gamification. Each phase ships something a real engineer
can use; nothing starts before the previous phase is demoable.

---

## Phase 0 — Parser preview demo ✅ (shipped)

Upload a CV → see exactly what an ATS extracts → mis-parses highlighted and
explained. FastAPI + Affinda (typed, cached, EU region), Next.js side-by-side
preview, three-level signals (parsed wrong / double-check / quiet note),
styled per STYLING_GUIDE.md in both themes.

## Phase 0.5 — Make it shareable (next)

Goal: a URL you can send to engineers and the co-founder can demo from a phone.

- Deploy: web on Vercel, api on a small host (Fly.io/Railway). CORS + env plumbing.
- Privacy before public traffic: pass `delete_after_parse` to Affinda, state
  plainly that CVs aren't stored, add basic rate limiting (protects credits too).
- Tune detection against a corpus of real CVs (10–20 volunteers, awkward
  formats: two-column, tables, exported from Figma/Canva). Track false
  positives — the tool's credibility is the signals' precision. Local parses
  are captured automatically (`api/.cache/`); promote with
  `scripts/save_fixture.py cache`, review with `scripts/report_signals.py`.
- Anonymous detection telemetry in production: log which rules fired at which
  severity — counts only, never CV content. We promised users nothing is
  stored; this is how detection still improves from real traffic without
  breaking that promise.
- Move the smoke suite from scratchpad into `api/tests/` and wire ruff + mypy.
- Small UX gaps: mobile layout pass, `?` keyboard hint, copy review.

## Phase 1 — Parse score (first scoring feature)

Goal: turn the signals into the first transparent score — "how well does your
CV survive an ATS," with every point traceable to a visible signal.

- Score = weighted roll-up of parse signals; the breakdown IS the UI, no
  black-box number. Show "what would change the score" next to each item.
- **Publish the methodology for the parse score alongside the score itself** —
  a public page explaining every component, weight, and detection rule in
  plain English. The moment we show a number, we owe users the page that
  explains it; this artifact is what makes "transparent" real rather than
  claimed. It ships in the same release as the score, not after.
- This is deliberately scoring *parseability* first (we already have the
  data), not content quality.
- Still no accounts; score lives in the session only.

## Phase 2 — Content signals (the linter grows rules)

Goal: code-review-style feedback on the CV's substance, still deterministic
where possible.

- Bullet lint rules: no metric, starts with weak verb, too long/too short,
  responsibility-vs-impact phrasing, tech mentioned but missing from skills.
- Tech-stack coherence checks (claims React but no JS anywhere, etc.).
- Claude API enters here for classification that heuristics can't do —
  Haiku for high-volume checks, cost-routed per CLAUDE.md. LLM output feeds
  *detection*, never rewriting.

## Phase 3 — JD matching

Goal: paste a job description → honest gap analysis, not keyword-stuffing
advice.

- Embeddings (text-embedding-3-small) for semantic match; show which
  requirements the CV actually evidences vs. merely mentions.
- Explicitly counter-positioned to Jobscan: "you match this; here's what you
  can't credibly claim."

## Phase 4 — Revision flow (in your voice)

Goal: help users fix flagged bullets without writing for them.

- Ask-what-you-meant flow: user answers 1–2 questions, we tighten *their*
  words. Sonnet-class model, SSE streaming (not WebSocket).
- This is the feature most at risk of violating the authenticity principle —
  build the guardrails (never generate claims the user didn't state) into the
  prompt contract from day one.

## Infrastructure (pulled in only when a phase demands it)

| Trigger | Add |
|---|---|
| Users want results to persist / history | Supabase (Postgres + Auth), local Supabase for dev parity |
| JD matching ships | pgvector on that same Postgres |
| First real deploy | minimal CI (lint + tests), Docker only if the host requires it |
| Credit costs bite | parse-result cache in Postgres keyed by file hash (replaces in-memory) |

## Non-goals (still)

Resume builder/templates, Affinda recruitment features (Resume Summary, ATS
validation, redaction), gamification, general non-tech CVs, auto-rewriting.

## Open questions

- Affinda unit economics at public-demo traffic — when does a rate limit or
  waitlist become necessary?
- Is the parse score one number or per-section grades? (Decide in Phase 1
  with recruiter co-founder input.)
- When JD matching lands, do we need our own skill taxonomy to fix cases the
  EMSI normalization gets wrong (Vercel → Linux Kernel)?

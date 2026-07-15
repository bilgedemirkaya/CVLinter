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

Goal: code-review-style feedback on the CV's substance. Content lint is a
separate lane from parse signals — quality vs parseability — and **never
touches the parse score**.

**Decided: there is no content-quality score, ever.** Real ATS scoring is
either parseability (can the machine read it) or JD-relevance (does it match
this role); a standalone "your content is 62/100" is exactly the fictional
number this product is positioned against. The parse score is a score
because parseability is objective and machine-measurable; content quality
is a judgment with no ground truth. Content lint therefore aggregates the
ESLint way — a **findings tally, not a grade**:

```
Content lint: 3 things to fix, 5 to consider
  ⚠ 3 bullets describe responsibility, not impact
  ⚠ 2 roles have no evidence of outcome
  · 1 bullet over 45 words
  · 4 first-person openers
```

Counts of concrete, itemized, defensible issues — every one traces to a
specific bullet. This answers "am I in good shape?" without fabricating a
quality percentage. The only legitimate content-adjacent number is
JD-relative ("you evidence 6 of 10 requirements for this role") and that
lives in Phase 3, anchored to a concrete job description.

### 2a — Deterministic lint (no LLM, no new costs)

- One finding engine, two consumers: content rules emit the **same Finding
  type** parse signals use, distinguished by a `lane` field
  (`"parse" | "content"`) — not a parallel structure. Same model, same
  rendering pipeline, same telemetry path; `content_lint.py` only
  contributes rules. (The shared type gets its rename from ParseSignal to
  Finding in this milestone's first commit.)
- Severity mapping for the content lane: `warning` renders as "to fix",
  `info` as "to consider"; `error` is reserved for the parse lane — nothing
  about writing style is an *error*.
- Launch rules: weak bullet openers ("Responsible for", "Worked on",
  "Helped"…), role with zero quantified bullets, bullet too long (wall of
  text) / fragment, first-person pronouns, stack coherence both ways (skill
  listed but never evidenced in bullets; tech evidenced repeatedly but
  missing from skills).
- Format checks (split across lanes by what they actually measure):
  - scanned/image-based CV via Affinda's `meta.isOcrd` — **parse lane**
    (OCR genuinely degrades extraction; this may be the single highest-value
    check for parseability),
  - page count from `meta.pages` — content lane ("3 pages; engineering CVs
    are conventionally 1–2"),
  - two-column layout detection from annotation rectangle geometry —
    content-lane note flagging parse *risk* on other ATSs,
  - font sanity (stretch: requires inspecting the uploaded file itself
    with a PDF library, not the parse response).
- Findings render under bullets in the preview (amber/teal, visually
  distinct from red mis-parses), with the tally-style summary above;
  the summary line separates the two lanes by the `lane` field.
- Methodology page gains a "Content lint" section listing every rule.
- Corpus precision pass before shipping, same as parse signals. The
  weak-verb and buzzword lists are the recruiter co-founder's to own.

### 2b — LLM-assisted rules (behind a flag)

- Judgment calls heuristics can't make: responsibility-vs-impact phrasing,
  vague unevidenced claims, tense/voice consistency.
- One batched Haiku call per CV (all bullets, JSON out, temperature 0),
  cached by CV hash like parses; `CONTENT_LLM` flag off by default;
  failures degrade to deterministic findings only.
- Authenticity enforced structurally: the output schema is
  classification-only — there is no field a rewrite could travel in.
- Telemetry extended with content-rule counts (same PII-guard test).

### 2c — Calibrate & ship

- Corpus precision review, methodology update, deploy. Content telemetry
  starts informing which rules earn their place.

## Phase 3 — JD matching ✅ (shipped)

Goal: paste a job description → honest gap analysis, not keyword-stuffing
advice.

- **Decision (2026-07-15): Haiku-only for v1, not embeddings.** The roadmap
  originally specified text-embedding-3-small, written before the llm_lint
  pattern was proven. A whole CV fits in one model call, which is where
  embeddings stop paying for themselves — so v1 is a single structured-output
  Haiku call (extract requirements, cite evidence by index, classify), no new
  vendor, no new key. Embeddings + pgvector return to the table if per-match
  cost or a persistent corpus ever demands them.
- `/match`: requirements classified **evidenced / mentioned / missing**.
  Honesty enforced in code, not prompt: "evidenced" requires a cited work or
  project bullet — a skills-list entry can never evidence a requirement;
  hallucinated citations are dropped. Every match shows its receipt bullets.
- The one legitimate content-adjacent number: "you evidence 6 of 10
  requirements" counts evidenced only, anchored to that posting.
  Counter-positioned to Jobscan: the output schema has no field for keyword
  or wording suggestions, structurally.
- Same operational pattern as the lint lane: cached by content hash + prompt
  version (`jd-match/v1`), 60s timeout, own rate-limit bucket, telemetry
  logs counts only. Methodology section shipped in the same release.
- Also in this release: disk caching became opt-in (`DISK_CACHE`, dev only) —
  production keeps CVs in memory only, matching the /methodology promise.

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
| JD matching needs embeddings (persistent corpus or per-match cost bites) | pgvector on that same Postgres |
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

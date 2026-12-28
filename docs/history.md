# What shipped, and why

The record of each phase as it landed: what changed, what was measured,
and the decisions behind it. Open work lives in [ROADMAP.md](../ROADMAP.md).

---

## Phase 0 — Parser preview demo ✅ (shipped)

Upload a CV → see exactly what an ATS extracts → mis-parses highlighted and
explained. FastAPI + Affinda (typed, cached, EU region), Next.js side-by-side
preview, three-level signals (parsed wrong / double-check / quiet note),
styled per STYLING_GUIDE.md in both themes.

## Phase 0.5 — Make it shareable ✅ (shipped)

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
  (2026-08-02: that page merged into /guide, which now carries the score
  mechanics and the commitments. The promise is unchanged, the artifact is
  one page instead of two.)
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

## Phase 3 — JD matching (built, removed 2026-08-02, rebuilt 2026-12-24)

**Rebuilt 2026-12-24** as `jd_match.py` + `POST /match`, a panel above the
report. Four groups instead of three: have / close / listed / missing.
"Close" needs a cited work line (shown); the similar tool is named only if
that line contains it. Skills are quoted from the CV's own skills section,
never the parser's renamed or inferred list. A row the code downgrades gets
a plain note for its new group, not the model's failed claim. All copy is
plain words: no "evidenced", no "requirements".

**Before the rebuild: not in the codebase.** It shipped, worked, and was deleted to keep
the product focused on the preview: the service, `/match`, the modal, and the
match view are all gone, and the report header carries a disabled "coming
soon" button. Everything below is the design to rebuild from, including the
guards that made it honest.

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
  production keeps CVs in memory only, matching the /privacy promise.

## Phase 4 — Fix flow, in your voice

Goal: make findings actionable — from "here's what's weak" to "here's your
own sentence, tightened" — without ever writing the user's CV for them.

This is the feature most at risk of violating the authenticity principle.
The guardrails are structural, same pattern as the lint/match lanes: the
model's output schema is a single revised sentence; a code-side fact guard
rejects any suggestion containing numbers that don't appear in the user's
own bullet + answers; nothing applies without explicit approval.

### 4a — Per-finding fix flow (retired 2026-12-26)

The `/revise` endpoint behind this was built but never wired into the UI,
so it was removed. Users edit their own lines in the preview instead (6d).
What follows is the original plan, kept for the reasoning.


- Content-lane, bullet-level findings get a "fix this" action (weak-opener,
  responsibility-phrasing, vague-claim, long-bullet, first-person,
  fragment-bullet, tense-inconsistent). Parse-lane errors keep guidance —
  a swapped employer/title is a layout problem, not a wording problem.
  Role-level rules (no-metric) join later.
- Rule-specific questions in the user's words ("What changed because of
  this work?", "What's the concrete number?"); answers optional where the
  fix is mechanical (tense, first person).
- One Sonnet-class call (`claude-sonnet-5` — revision is judgment work, the
  documented reason to go above Haiku). Composes ONLY from the original
  bullet + the user's answers. Non-streaming: a one-sentence output is too
  short to stream (deviation from the earlier SSE note, deliberate).
- Diff shown, user approves / edits / rejects. Approved changes accumulate
  into a change list — downloadable and copyable, works for any file type.

### 4b — ATS-safe export (the one template)

- **Decision (2026-07-15): exactly one classical template, ever.** Not a
  resume builder: no gallery, no design options. A deliberately plain,
  single-column, parse-optimal layout that renders the parsed CV with the
  user's approved fixes applied — the "ATS-safe copy" of the CV they
  already wrote. PDF download.
- Content comes only from the parse + approved fixes; the export can never
  contain a sentence the user didn't write or approve.
- Summary lint lands here too: deterministic rules for the summary section
  the user wrote (length, vagueness, buzzwords — recruiter co-founder owns
  the lists), fixable through the same flow. We do NOT generate summaries:
  Affinda's Resume Summary endpoint stays a non-goal (recruiter-side AI
  writing content).

### 4c — JD evidence strengthener

- On "mentioned"/"missing" requirements from the JD match: "strengthen
  this" asks what the user has actually done that demonstrates it. With
  real evidence, the fix flow tightens THEIR answer into a bullet
  suggestion (approve → change list / export). Without it, we say so
  honestly: don't claim it.
- Explicitly NOT a "tailor to JD" button — no keyword insertion, no
  generated claims. This stays the counter-position to Jobscan.
- Option noted: Affinda's Job Description parser could replace Haiku
  requirement-extraction if corpus/telemetry shows misfires — costs
  per-JD credits, so only if precision demands it.

## Phase 5 — A real website ✅ (api.cvlinter.com DNS pending; 4c remains)

Goal: the product face stops looking like a side project. The tool is the
brand — the site should demonstrate it, not just describe it.

### 5a — The self-linting hero ✅

- The landing headline lints itself, ESLint-homepage style: it types
  "Find and fix problms in your CV.", a red squiggle appears under the
  misspelling, an editor-style diagnostic popover opens (the reason + a
  Quick Fix), the fix applies, the squiggle clears. The product's whole
  pitch in four seconds, no copy required.
- The interaction is ESLint's; the styling is ours (warm stone + amber,
  STYLING_GUIDE tokens) — we borrow the moment, never the brand.
- Honors prefers-reduced-motion: the corrected headline renders statically.

### 5b — Results page visual elevation ✅

- The report speaks the hero's editor-diagnostic language: findings grouped
  by severity, each one the user's own line with the offending fragment
  squiggled in its severity color, an inline diagnostic card with the
  `cvlinter(rule-id)` tag, and the fix flow as the card's action rows
  ("Quick fix" / "Tighten my words"). Extraction view uses the same
  squiggles for mis-read fields and skill chips. Information architecture
  unchanged.

### 5c — Launch hygiene ✅ (code side)

- /privacy page: the per-service register (givemeajob.io style) — what
  each of Fly, Affinda, Anthropic, and Vercel receives and what persists.
  Changes in the same release as the behavior, same rule as the guide.
- OG image: the self-linting hero moment as a share card, generated by
  next/og from vendored Geist Mono (OFL); `metadataBase` + twitter card,
  robots.txt + sitemap.
- Custom domain: code is ready (CORS default already allows cvlinter.com,
  metadata assumes it). Remaining is ops, not code: point cvlinter.com at
  Vercel, `fly certs add api.cvlinter.com`, set `NEXT_PUBLIC_API_URL` on
  Vercel and `ALLOWED_ORIGINS` on Fly.
  **Broken in production as of 2026-08-11**: the frontend is built with
  `NEXT_PUBLIC_API_URL=https://api.cvlinter.com`, but that hostname resolves
  to Vercel (404 DEPLOYMENT_NOT_FOUND) instead of Fly, and `fly certs list`
  reports it "Not verified". Every API call from prod fails, which the
  browser reports as a CORS error because a Vercel 404 carries no
  Access-Control-Allow-Origin header. The API itself is healthy at
  cvlinter-api.fly.dev. Fix is DNS (A 66.241.125.113 + AAAA
  2a09:8280:1::149:3886:0) or repointing the env var.
- Sample report (2026-08-01): "no CV handy? see a sample report" on the
  landing page loads a fictional engineer's CV analyzed by the real
  pipeline at build time (api/scripts/build_sample_report.py writes
  web/src/data/sample-report.json; rerun it when detectors change). Zero
  credits, instant, shows the misread + fix flow + preview end to end.

## Phase 6 — Make the findings act on ✅

### 6a — The rule catalog (2026-08-03)

The linter had 28 checks and no one place that described them. A finding
told you what was wrong and never what right looks like.

- `api/app/rules.py` is now the single source of truth: id, lane, title,
  why it matters, a before/after fix pattern, and a `priority` (fix order
  across the whole report, parse errors ahead of writing notes).
- `Finding.rule` is required and must be a catalog key; the finding carries
  the rule's `fix_hint` and `priority`, so the report can show the fix
  pattern next to the problem and rank what to do first. Pinned by
  `tests/test_rules.py`, including that a rule's lane matches the lane it
  gets emitted in (a content rule on a parse finding would move the score).
- Report: a "Start here" block above the document lists the three
  highest-priority findings with their fix pattern; clicking one switches to
  problems mode and scrolls to the line. Problem tooltips gained a
  "Better:" line.
- /guide#rules is generated from the catalog
  (`scripts/build_rule_catalog.py` → `web/src/data/rules.json`), so the
  public rule list can't drift from the code.

Deferred: new deterministic rules (skill casing, AI-ish phrasing,
superlatives, percentages with no baseline) and a precision harness over
the fixture corpus. Word lists behind judgment rules need the recruiter
co-founder's sign-off first.

### 6b — The preview becomes a real editor (2026-08-10)

- **Delete**: clearing a line commits it as a fix with an empty revision, and
  the renderer drops it. Works on bullets, the summary, skills lines, dates,
  entry heads, contact fields, project links and the name. An entry with
  nothing left disappears; a heading cleared to nothing removes its whole
  section (a body with no heading extracts worse than no section). Deletions
  show in the diff under "removed" with a revert, which is the only way back
  once a line is off the page. Clearing a field you had ADDED just undoes the
  addition.
- **Project links**: a project with no URL shows a preview-only "+ link"
  slot, one per project; an existing link is editable like any other field
  and stays a real anchor in the PDF. `_contact_bit` generalized to
  `_editable_field` (the two callers need the same behavior now).
- **Mapper**: project URLs no longer keep the punctuation around them.
  `\S+` was swallowing the bracket in "(github.com/x)", which exported a
  broken href and rendered a stray bracket.
- **Section headings, the big one**: heading detection was ALL CAPS only,
  matched by substring. Affinda returns one long line with the source
  layout's breaks collapsed, and in our 27-CV corpus *no* extraction has an
  ALL-CAPS skills heading while 12 write it in Title Case, so every one of
  those CVs exported with no skills section at all. `heading_spans()` in
  models.py is now the single definition (three copies before: models,
  content_lint, mapper) and matches both cases. Case can't decide it alone,
  so shape does: what follows a heading is section content, never a
  lowercase word, a comma, or a period, which is what keeps "TAV
  Technologies in Istanbul" and "Acme Technologies, Krakow" from reading as
  a skills section. A colon after an end marker means a category label
  inside the section ("Languages: Go"), not the next section.
  Measured over the corpus: 8 CVs gained their real skills section, 12
  unchanged, 0 lost, 0 scores moved.
- **Preview geometry, two bugs**: the page-break marker was derived from the
  sheet's own height, and the sheet is one page tall by design, so EVERY CV
  got a "page 2" line drawn near the bottom of page 1. Markers now come from
  the page count WeasyPrint reports, so a one-page CV gets none. And the pane
  now grows with the scaled document up to one page's height and scrolls past
  that, instead of a fixed 1125px that left dead paper under a short CV and
  looked like a cut-off page. Audited the PDF side over the 27 cached
  parses: none exceeds its source page count, so the fit ladder was fine.

### 6c — Bold, and rows you can add (2026-08-10)

- **Bold** is the only formatting the editor offers, and it travels as
  `**markers**` in the fix text, never as HTML. The editor stays
  plaintext-only (nothing pasted can carry markup) and the server escapes CV
  text BEFORE turning the markers into `<strong>`, so the only tag that can
  appear is the one we write. Selecting text inside a line being edited opens
  a small popup with a B, centered just above the selection (so on a wrapped
  bullet it tracks the selected row, not the whole line); cmd/ctrl+B does the
  same, and with nothing selected it toggles the whole line. Markers never
  nest: a selection that already carries bold anywhere inside it comes off
  instead, which is what stops a bare toggle on a partly-bolded line from
  mangling it. The popup lives in the sheet so it scrolls with the document,
  and carries the inverse of the sheet's zoom so it stays a readable UI size
  at any pane width. Reopening a line rebuilds the markers from
  `<strong class="bold">`, so a second edit can't flatten the bold; the
  class is what separates the user's own bold from the skills section's
  inferred category label. Explicit bold on a skills line wins over that
  label. `lint_line` strips markers before it runs, so bolding an opener
  can't hide the rule from the re-check.
- **Skills rows**: the section ends with a "+ add a line" row in the
  preview; filling it adds a category line of the user's own words and a
  fresh empty row appears after it. Keys are `__add-skills-N__` and are
  never reused, so deleting a row can't resurrect it. If every row is gone
  the section disappears in the preview exactly as in the PDF, which is the
  invariant that keeps the two from drifting.
- A CV with no skills section at all still gets none: adding the section
  itself is a separate decision (it borders on the never-fabricate rule).

### 6d — The score sees what it could not (2026-09-02, parse-score/v3)

The score was a faithful roll-up of findings, and whole categories of real
parse failure produced no finding at all, so it was confidently wrong.

- **Skills existence is the candidate's own section**, not Affinda's list
  inferred from prose (`has_own_skills_section` in `content_lint.py`, the
  same ground truth the export renders from). Six corpus CVs carried a
  full-weight 92-99 skills score for a section they never wrote; they now
  get an advisory and drop out of the roll-up.
- **Projects can fail.** It had weight 10 and no detectors: 23 corpus CVs
  scored a projects section and exactly one ever came in under 100.
  `SECTION_HEADING_MARKERS` gained a `projects` key (it had none, so
  `raw_text_has_section("projects")` was always False), and a projects
  heading with nothing under it is now a parse failure like any other
  section. No heading and no projects stays silent: it is optional, and
  `test_projects_absence_is_silent` pins that.
- **Two detectors.** `project-missing-name` (content with no name) and
  `projects-merged`, which fires when an entry links to something other
  than itself. That is the 2026-08-11 misfire where Affinda read VisProbe
  and CVLinter as one project and lost a name. Measured before shipping: 0
  false positives across the 23 corpus CVs with projects. Note the heading
  markers are plural-only on purpose: matching a singular "Project" would
  fire on "Project Management" and "Project, supervised by".
- Corpus effect: 6 of 28 CVs moved, all six the phantom-skills case, by 1
  to 3 points. 22 identical. One CV also gained `project-missing-name`.

### 6e — Stop blaming candidates for the parser's taxonomy (2026-12-24, parse-score/v4)

`skill-misread` reported Affinda's skill normalization as the candidate's
error: "LLMs:" read as "LMMS", "Vercel" as "Linux Kernel", "Vite" as "VPN".
Across 31 corpus CVs it fired 255 times, lowered 22 scores by up to 10
points, and penalized our own ATS-safe exports by 4 to 7. Its premise
(recruiters search the normalized name) is false for most ATSs, which
search the words the candidate wrote, and the candidate can't fix a rename
anyway.

- **Decision (locked):** a parser's renaming of a correctly written skill
  is never a finding and never costs points. The rule and its helpers are
  deleted; the skills section now loses points only when the parser fails
  to read it at all.
- Considered and not built: a check for words the PDF split ("Re dis",
  "Ver tex AI"), which are real file problems every ATS sees. Measured on
  the corpus it found 1 real case in 31 CVs and missed the other, so it
  isn't worth a rule yet.
- Known consequence: the skills section is now 100 for almost every CV
  that has one, while still carrying weight 25 in the roll-up. Whether to
  lower that weight is a calibration question for the corpus.
- Also new on 2026-12-24: `typo` (spelling, deterministic, precision
  first) and the level/target-role questions (`profile_lint.py`,
  `POST /recheck`), asked while the CV parses.

### 6w — A first job's pay range; thin countries dropped (2026-12-28)

- With under a year of experience the pay card said "Too early for a
  range". It now shows a first job's range: from the median to where the
  top quarter starts for developers in their first two years, with the
  same state and big-city adjustments and no job-switch raise.
- Countries where every experience band was scaled from too few answers
  (none with 30 of its own) are gone: BD, CL, CN, CO, EE, HR, ID, LT, LV,
  PH, RO, RS, RU, SG, SI, SK, TW. 35 countries remain. Rebuilt from the
  survey files; no other number moved.

### 6v — Extraction table, and a sidebar fix in our reader (2026-12-28)

- `docs/extraction-table.md`: Affinda, pdfplumber, our reader and
  pymupdf4llm scored on three made-up CVs (`docs/extraction/`), built and
  measured by `api/scripts/extraction_table.py`. 3 Affinda credits, cached.
- Findings: Affinda kept 6 of 15 bullets whole; plain pdfplumber mixes a
  sidebar into bullets (1 of 5 whole); spaced-out headings break every text
  reader; names, accents and contact details survive everywhere.
- It caught two bugs in our column reading, both on a sidebar that holds
  the name: a split through the sidebar's top lines also "worked", so the
  top six lines read across; and a big name beside the first heading put
  the header boundary through it, dropping "Experience". Now the split with
  the shallowest header wins, and only lines that end above a column count
  as header. The 4 real CVs still read as one column.
- pymupdf4llm is AGPL, so it is never a dependency: `uv run --with`.

### 6u — Interview prep in job match (2026-12-28, questions/v1)

- After a match, "show likely questions" asks Haiku for questions an
  interviewer for this job would ask this person: dig-in questions on the
  lines the job cares about (have/close), and scenario questions for its
  gaps (listed/missing). Each says what the interviewer is checking.
- Built to set Cvlinter apart from keyword matchers: questions come from the
  person's own lines, not a generic list.
- Code checks every question: a dig-in must cite a line the match already
  cited for that ask; scenarios only on gaps; at most 4 + 3. No answers are
  ever written (principle 2).
- One extra Haiku call, only on click; counts toward the daily AI limit.

### 6t — Direction debate: misread bullets, honest copy, field changes (2026-12-28, jd-match/v19)

A four-round debate between two agents (an evidence lead and a friend who
knows engineers) on whether AI screening changes what Cvlinter should do,
and how it differs from Resume Matcher. Shipped from its list:

- **Misread bullets** (`misread-bullets`, parse lane). A made-up CV with
  seven clean bullets came back from Affinda as four pieces, two cut
  mid-sentence, and scored 100. We now read the file's own bullet lines
  (`parsing/bullets.py`) and compare them with the parser's
  (`checks/misread.py`). A joined or cut bullet lowers the score, and the
  writing checks, the AI lint and tailoring skip that job's bullets. Our
  own export reads back whole (pinned by test).
- **No degree-split check.** Affinda split 5 of 32 saved degrees
  ("MSc in Computer" + "Science") even when written in the common form.
  Accurate, but nothing the candidate can fix, so it isn't reported (the
  same call as parser skill renames).
- **Copy we can back.** "Read score" instead of "reads 96/100 of your CV
  correctly"; /guide says the weights are our choice; "some hiring systems
  reject" and similar lines rewritten to what can be shown; page-count and
  long-bullet text now match the code; the three AI-judged checks are
  marked on /guide.
- **Plain text tab**: the text the reader pulled from the file, as an AI
  screener gets it. /guide answers "AI reads CVs now, does this still
  matter?".
- **Job match** gets the user's level and target role, names a field
  change (backend engineering to AI safety research), and fits next steps:
  work-based for the same field, track-record building for a new one. A
  "have" line the AI lint calls unproven is marked so.
- **Pay** stays above the CV (the maker's call); its card now says the
  job-switch raise is a rule of thumb.

### 6s — Pay data: US states, 52 countries (2026-12-28)

- US pay scales by state: software developers' median pay in the state
  over the national median, from BLS wage statistics (May 2025, public
  domain, fetched by `build_pay_table.py`). California 1.28, Mississippi
  0.70; Alaska has no figure. The state comes from the CV's location
  ("Austin, TX") or the job post, and the pay card has a picker.
- 52 countries, up from 31. A band with under 30 answers is estimated
  from the nearest measured band along the experience curve of the
  countries that have every band; a country needs 40 answers in all.
  Ukraine and Argentina are in USD; Bulgaria and Serbia in EUR.
- Answers more than 6x from the country's median are dropped as monthly
  pay typed into a yearly field.
- Checked against published 2025/26 figures for every country. Most are
  within about 25%. The survey runs high where many respondents work
  remotely for foreign companies (Colombia, Mexico, South Africa,
  Argentina), and low in Russia and Indonesia. Left as measured: the card
  shows its source and answer count.

### 6r — Backup reader: two columns and loose accents (2026-12-28, structure-cv/v5)

- **Columns from the file.** `parsing/layout.py` finds the gap between two
  columns from word positions. Our reader reads each column top to bottom
  (it read across both, so a sidebar skill landed in a job bullet), and the
  two-column check now rests on the PDF for both readers. Affinda's entry
  positions flagged a one-column CV whose dates sit right of each job line;
  they are only used now for Word files. A strip of dates is not a column.
- **Loose accents.** pdflatex draws "ç" as "c" plus a cedilla glyph, and
  every reader got both. `letters.join_accents` joins an accent glyph to the
  letter it sits on; same repair path and finding as AY!E. The name now
  comes from Affinda's raw text, since its name parts split at the accent.
- **Spend.** The reader's Haiku call counts toward the daily AI limit but is
  never paused by it.
- **Still open.** Tested on 4 real one-column PDFs and made-up two-column
  ones; no real two-column CV in the test set yet.

### 6q — Launch list (2026-12-27, jd-match/v17)

From the product debate (VP of Product and Growth Manager agents, three
rounds; the log stays out of git). Both signed one list:

- A daily ceiling on what job match and the AI writing checks spend
  (`AI_DAILY_LIMIT_USD`, default $5, worked out from each response's
  tokens). The backup reader is never counted or stopped, so uploads keep
  working when the AI budget runs out. Job match says it's paused; the
  writing checks quietly fall back to the rules.
- The report says which reader read the CV. On the backup reader the
  score likely flatters, and the line under it says so.
- A warning before leaving the page, or following a link off it, with
  unsaved edits.
- Landing: the headline drops "before an ATS does" (coverage now calls
  auto-reject a myth), says what you get and "open source (MIT)", links
  to who sees your CV, and the sample report is a button with its own
  page, /sample.
- Problems: "Start with" names the most urgent one, and n / p step in
  priority order. Each tooltip has "wrong?", which logs the rule id and
  the reader only (`flag_metrics`), so misfiring checks show up.
- Job match leads with the count. The 0-10 moved behind "details" with
  its sum spelled out, and the apply / stretch / mismatch word is gone:
  both numbers come from groups the model sorts, so neither is a verdict.
- The pay caption says base salary only and how many survey answers the
  range rests on.
- "People to contact" removed, model field and prompt line included.

Not for launch: a /pay page with no upload (waits for US city bands), a
/report route, save-in-browser.

### 6p — Haiku 4.5 to Haiku 5.5 (2026-12-27)

- All three calls (job match, writing checks, backup reader) moved to
  `claude-haiku-5-5`, a tenth of the per-token price. Thinking now counts
  as output, so a call costs about a quarter to a fifth of before:
  job match about $0.004, writing checks about $0.001, backup reader
  about $0.002.
- Measured on the 6 job-match pairs and the 33-CV corpus, against 4.5:
  - Job match (medium effort): answers moved no more than a meaningless
    prompt edit moves them. Where the two disagreed, 5.5 was usually the
    stricter and right one (C++ isn't C; a Python daemon isn't systems
    programming; research years aren't industry years).
  - Writing checks (high effort): far fewer "no proof" flags on bullets
    that do have a number. A new line in the prompt says present tense
    describing what a system does is not a tense problem.
  - Backup reader (medium effort): as good as 4.5 or better on every
    field compared with Affinda.
- Cost of the switch: slower. Job match about 26s (was 15s), writing
  checks about 8s (was 2s), backup reader about 12s (was 8s).
- 5.5 takes no temperature, so a rerun can differ slightly. Results are
  cached by content, so the same visitor sees the same answer.

### 6o — Job-match prompt measured and trimmed (2026-12-27, jd-match/v15)

- `scripts/eval_match.py`: runs fixed (CV, job post) pairs through the
  prompt and the code checks, and with `--ablate` removes one rule at a
  time. The pairs are real CVs and stay outside the repo.
- Finding: at temperature 0 a rerun is identical, but any edit, even a
  trailing newline, moves readiness by 1 to 3 points on some pairs. 15 of
  18 rules couldn't be told apart from that. Without expected answers for
  each pair there's no way to say which version is right, only which is
  different.
- Cut 58 words (752 to 694): the rules code now enforces (real line
  numbers, "70k" read as 70000, names must be in the post, no em dashes,
  no course sites) and a duplicate of the no-CV-advice rule. A deeper cut
  to 562 words moved readiness up on 4 of 6 pairs (less strict), so it
  waits for expected answers.

### 6n — Our reader as Affinda's backup (2026-12-27)

- Affinda reads first. When it can't answer (out of credits, refused,
  unreachable, over 60s, or past `AFFINDA_DAILY_CAP` real calls today,
  default 50, cache hits free) our own reader takes the upload.
- `parse_metrics` logs which reader answered (`parser=affinda|own`), so
  launch day shows how often the backup ran.
- Privacy page: the backup sends the CV's text to Anthropic.
- Tests pin `ANTHROPIC_API_KEY` empty too: the fallback would otherwise
  reach Anthropic from a test.

### 6m — Own parser (behind a switch), Türkiye pay, four-CV check (2026-12-27)

- Own parser: pdfplumber / python-docx pull the text, one Haiku call sorts
  it into the same shape Affinda returns, and code checks every field
  against the text (names and employers word for word, dates by year,
  email, phone and links by pattern). Off by default; `PARSER=own` turns
  it on. `scripts/compare_parsers.py` compares both parsers.
  Before switching: a two-column read check from word positions, a
  broken-glyph check (both parsers read "AY!E"-style names), guards for a
  thesis listed as a project and a dropped "Co-Founder" title, and the
  privacy page naming Anthropic as the reader of the whole CV.
- Türkiye in the pay range, from ASELSAN's 2026 engineer scale (monthly
  pay x 16 salaries), private companies taken as 20% higher; Istanbul is
  the big city. Each country shows its own source.
- Fewer false alarms from four real CVs: "eval" and "recommender" are not
  typos; profile sites (LinkedIn, GitHub) and phrases from a sentence are
  not tools to add to the skills section.

### 6l — Match accuracy and report noise (2026-12-27, jd-match/v13, parse-score/v5)

From running 6 cached CVs against 6 real job posts:

- One thing per ask, and the model lists each ask's tool names (`terms`).
  Code searches the work lines for them: a name a work line contains lifts
  the row to have; half of "Python and PyTorch" is close, not missing.
- No generic next step. A row with no fitting step shows none ("take a
  short course" was offered for a degree and for mentoring).
- Tailoring: at most 2 moves, 2 questions, 2 cuts. Questions only for
  named tools ("Used PyTorch here?").
- Removed `low-confidence-field`: 33 flags over 31 CVs, nearly all on
  correct reads. Score method v5.
- Open-source credits the parser files as jobs (title Contributor or
  Maintainer) skip the job rules: dates, bullets, numbers, writing checks.
- Names wrapped onto two lines in the PDF are joined.

### 6k — CV first, job match beside it (2026-12-27)

- The read score is one line ("Software reads 96/100 of your CV
  correctly"), section bars behind "details". Reading problems already sit
  on the CV in the problems view.
- Missing name, email, phone or location: the problem sits on the empty
  "+ phone" slot and its fix, "add phone", opens it for typing.
- "match a job" is a button on the CV toolbar; the panel opens beside the
  CV (3:2) on wide screens, under it on phones. Its table is now a list.

### 6j — Calculate again, reach out, typical pay (2026-12-27, jd-match/v10)

- "Calculate again with my changes": `/match` takes the user's fixes; the
  model sees lines as edited (deletions drop out) while tailoring keys
  stay the original text. Shows the previous score next to the new one.
- Reach out: full names the post gives (checked verbatim), linked to a
  LinkedIn people search with the company, never a guessed profile; emails
  found in the post text by code.
- Typical pay when the post states none: the survey band for the job's
  country (code), city (must be in the post) and years (stated in the post,
  else implied by the title's level). Null when any of it is missing.

### 6i — One story, tailoring, readiness (2026-12-26, jd-match/v9)

The report is four numbered steps on one page: 1 what software reads,
2 what you could earn, 3 fix your CV, 4 aim it at a job. The header's job
match button is gone; step 4 is always there.

- Tailoring, computed in code from the match, never adds words: move the
  line the job cares about most to the top of its entry (one click, sent
  as `bullet_order` to preview and export), cut an uncited bullet from an
  entry with 4+ bullets (a normal deletion fix), or open a line the model
  says may hide a missing ask (`could_show_in`) for the user to edit.
- Readiness 0-10 from the table: required asks weigh 2, nice-to-haves 1;
  have 1, close 0.6, listed 0.4, missing 0. 7+ apply, 4-6 stretch, else
  mismatch. Shown as a bar, labelled an estimate.
- Pay in the post: kept only when its numbers appear in the post text.

### 6h — Quick fixes (2026-12-26)

Problems with exactly one right answer carry a `quick_fix` (find, replace)
from the server: a typo's correction in the word's own case, and a leading
"I" dropped, offered only when that "I" is the line's only first person so
the click clears the problem. The tooltip's "fix" button applies it through
the normal edit path, so it shows in changes and reverts like any edit. No
quick fix for anything that could change what a line claims.

### 6g — Job match next steps (2026-12-26, jd-match/v7)

Every ask the candidate doesn't fully have gets a next step: a side
project, hands-on use at work, open source, or a course, specific to the
ask but never naming a provider. The top three required gaps are listed
above the table. Guards in code: no step for "have", a plain default when
the code moves an ask to another group, and any step that talks about
writing ("add your years to the CV summary", seen live) is replaced. The
model now also sees each job's dates, so "5+ years" asks are judged.

### 6f — Pay check: what you could ask for next (2026-12-26)

A rough yearly pay range in the report, for fun and motivation. Not an
offer and not a judgment of the CV: editing the CV never moves it.

- Starting point: the user's own pay if they type it, otherwise the middle
  half (25th to 75th percentile) of what employed developers in their
  country with the same years of experience earn, in local currency.
  Source: Stack Overflow Developer Survey 2025 + 2026 (ODbL 1.0, attribution
  shown). `api/scripts/build_pay_table.py` turns the survey CSVs (not
  committed) into `web/src/data/pay-table.json`; a band needs 30 answers.
- Big city: +10% low end, +15% high end. Changing jobs: +10% to +40%, a
  stated rule of thumb, not data. Both on /guide#pay.
- Inputs come from Affinda (`totalYearsExperience`, geocoded country and
  city) into `ParseResponse.pay_inputs`; the user can change all of them.
- Runs entirely in the browser (`web/src/lib/pay.ts`): pay the user types
  never reaches the server, so there's nothing to log or store.
- Known limits: country-wide data, no company or skill signal. Turkey,
  Argentina and Ukraine are left out (inflation or split currencies make
  the two survey years disagree).

## Export fidelity in education ✅ (fixed 2026-12-22)

The export now prints each education entry in the candidate's own words:
the entry's raw text from the parse, dates removed (`Education.line`),
instead of gluing Affinda's degree and major fragments back together. Over
the 29-CV corpus that took entries printed verbatim from 26 of 72 to 61 of
72; the other 11 differ only where dates sat mid-line and the two halves
join. Details after a bullet (GPA) stop the line, and a line longer than
140 characters (a coursework list with no bullet to cut at) falls back to
the old fields. Entries with no school and no dates (8 of 80: "Camps",
"Pathology", a degree named in the summary) are left out of the export and
reported as `education-fragment`, instead of drawing "add dates" advice.

Still dropped, as before: details after a bullet, such as GPA. Rendering
them as bullets under the entry needs apply_fixes to cover education.

## Affinda outage (2026-12-22)

Every new parse failed with 403, locally and in prod. Key, workspace and
document type were verified to belong together; the account was a trial
that could no longer create documents, and the error shown to visitors
blamed "IDs from a different organization". Now visitors see one plain
sentence, the server log names the ids sent and both possible causes, and
`api/scripts/check_affinda.py` separates the cases in one run. Resolved
once the account came off the trial.

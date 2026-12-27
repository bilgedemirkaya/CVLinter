# Cvlinter — Styling Guide

The visual and interaction standards for Cvlinter. Warm-precise with terminal/IDE energy. Monospace-forward but not cold. Both themes are first-class. Creative energy lives in small details — copy, empty states, the occasional easter egg — not in motion or decoration.

The north star: a tool that feels like it was made by engineers who care, for engineers who'll notice. Clean enough to trust, warm enough to enjoy, restrained enough to never get in the way.

---

## 1. Personality

**What we are:** precise, calm, quietly confident. A well-configured terminal. A good linter. Documentation you actually enjoy reading.

**What we're not:** a marketing site, a gamified app, a cold enterprise dashboard, or a tool trying to be funny.

Three words to hold in mind while designing: **precise, warm, unhurried.**

The warmth is the differentiator. Most developer tools land cold — pure grayscale, sharp edges, zero personality. We keep the technical rigor but soften the temperature: warmer neutrals, a little more breathing room, copy that sounds like a person. The result should feel like a senior engineer explaining something clearly over coffee, not a system emitting output.

Restraint is the discipline. Every creative touch earns its place. When in doubt, remove it.

---

## 2. Color

Both themes are designed together, not one adapted from the other. Neutrals are warm (a hint toward stone/sand, never blue-gray). One accent, used sparingly.

### Warm neutral scale

Use warm grays (stone family), not cool grays (slate). This single choice is most of the "warmth."

**Dark theme:**
```
--bg-base:        #1a1917   /* warm near-black, page background */
--bg-surface:     #232120   /* cards, panels */
--bg-elevated:    #2c2a28   /* raised elements, hover states */
--border-subtle:  #35322f   /* dividers, quiet borders */
--border-default: #423e3a   /* standard borders */
--text-primary:   #f0ede8   /* warm off-white, primary text */
--text-secondary: #a8a29a   /* secondary text, labels */
--text-tertiary:  #6f6a63   /* hints, disabled, placeholders */
```

**Light theme:**
```
--bg-base:        #faf9f7   /* warm off-white, not pure white */
--bg-surface:     #ffffff   /* cards, panels */
--bg-elevated:    #f5f3f0   /* raised elements, hover states */
--border-subtle:  #ebe8e3   /* dividers, quiet borders */
--border-default: #ddd8d1   /* standard borders */
--text-primary:   #1c1a18   /* warm near-black, primary text */
--text-secondary: #5f5a53   /* secondary text, labels */
--text-tertiary:  #98928a   /* hints, disabled, placeholders */
```

### Accent

One accent, both themes. A warm amber/ochre — reads technical but not cold, distinct from the sea of blue/indigo dev tools.

```
--accent:         #c9821e   /* primary accent — links, focus, primary action */
--accent-hover:   #b0701a   /* accent hover */
--accent-subtle:  #c9821e1a /* accent at 10% — subtle backgrounds, selected rows */
```

Use the accent for: primary buttons, focus rings, active/selected states, links, the one thing on a screen you want the eye to go to. Never for large fills. If more than ~5% of a screen is accent-colored, pull back.

### Status colors

For parser mis-parses, later scoring feedback, and system states. Warm-shifted, not neon.

```
--status-good:    #5e8c5a   /* warm green — strong, passing, correct parse */
--status-warn:    #c9821e   /* amber (same as accent) — needs attention */
--status-error:   #c25450   /* warm red — mis-parse, failing, flagged */
--status-info:    #5a7a8c   /* muted teal — neutral information */
```

Status colors appear as small dots, thin underlines, or short text — never as background fills across large areas. A screen with several errors should not feel alarming; the warm-shifted red is deliberately calmer than a pure red.

### The one place bold color is warranted

The parser-preview mis-parse highlighting. When a field is wrong, `--status-error` gets used at full strength with a subtle background wash (`--status-error` at ~8%). This is the demo's focal point; it's allowed to draw the eye. Everywhere else, color stays quiet.

---

## 3. Typography

Monospace-forward. Not monospace-only — that tips into gimmick and hurts readability for longer prose.

### Type families

```
--font-mono:  'Geist Mono', 'JetBrains Mono', ui-monospace, monospace;
--font-sans:  'Inter', ui-sans-serif, system-ui, sans-serif;
```

**Monospace is the signature.** Use it for:
- All numbers, scores, metrics, percentages
- Field names and field values in the parser preview
- Code, JSON, file names, paths, versions
- Labels and micro-copy (section eyebrows, table headers, badges)
- Buttons and navigation

**Sans-serif is for reading.** Use it for:
- Body prose (explanations, descriptions, help text)
- Anything longer than ~2 lines
- Headings if they're sentence-length

The rule of thumb: if it's a *label* or a *value*, monospace. If it's a *sentence meant to be read*, sans. This mix keeps the terminal energy while staying readable.

### Scale

An 8px-based type scale, restrained. Six sizes is plenty.

```
--text-xs:    12px / 16px   /* micro-labels, eyebrows, badges */
--text-sm:    14px / 20px   /* secondary text, table cells, captions */
--text-base:  15px / 24px   /* body default (15, not 16 — slightly tighter, more technical) */
--text-lg:    18px / 28px   /* subheadings, lead paragraphs */
--text-xl:    24px / 32px   /* section headings */
--text-2xl:   32px / 40px   /* page titles (rare) */
```

### Weight

```
--weight-regular:  400   /* body, most text */
--weight-medium:   500   /* emphasis, labels, buttons */
--weight-semibold: 600   /* headings */
```

Avoid 700+. Bold weights read marketing-y and clash with the restrained tone. Semibold is the ceiling.

### Type details that add warmth

- **Letter-spacing on mono labels:** micro-labels in monospace get a slight positive tracking (`0.02em`) — makes uppercase mono labels feel intentional, not cramped.
- **Eyebrows in uppercase mono:** small section labels ("PARSER OUTPUT", "EXPERIENCE") in uppercase monospace at `--text-xs` with `--text-tertiary` color. This is the strongest single "IDE energy" signal.
- **Numbers always mono, always tabular:** use `font-variant-numeric: tabular-nums` on any number that might change or align in a column. Scores, counts, percentages.

---

## 4. Spacing & layout

Generous but not sprawling. The warmth comes partly from breathing room.

### Spacing scale (8px base)

```
--space-1:  4px
--space-2:  8px
--space-3:  12px
--space-4:  16px
--space-6:  24px
--space-8:  32px
--space-12: 48px
--space-16: 64px
```

- Card internal padding: `--space-6` (24px) standard, `--space-4` (16px) for tight cards
- Space between major sections: `--space-12` minimum
- Space between related elements within a section: `--space-4` to `--space-6`
- Line-level gaps (label to value): `--space-2`

### Radius

```
--radius-sm:  4px    /* inputs, small buttons, badges */
--radius-md:  6px    /* buttons, cards */
--radius-lg:  8px    /* panels, larger surfaces */
```

Avoid `--radius-xl` and pill shapes. Softly rounded, not bubbly. The terminal energy wants edges that are gentle but present.

### Borders over shadows

Elevation comes from borders + background shifts, not drop shadows. This is core to the flat, precise, IDE feel.

- Default separation: 1px `--border-subtle`
- Interactive/emphasized: 1px `--border-default`
- Never use more than a barely-there shadow. If a shadow is used at all, it's `0 1px 2px rgba(0,0,0,0.04)` and no more.

### Layout principles

- Content max-width for prose: ~720px. Wider for the two-column parser preview.
- Left-align almost everything. Centered layouts read marketing-y.
- Prefer a clear single column that breathes over a dense grid.

---

## 5. Motion

Minimal and functional. Motion confirms and clarifies; it never entertains. (Per your direction, the creative energy is in details, not motion — so motion stays quiet.)

```
--transition-fast:  120ms ease-out   /* hovers, focus */
--transition-base:  180ms ease-out   /* most state changes */
--transition-slow:  280ms ease-out   /* panel reveals */
```

Rules:
- Hover/focus feedback: `--transition-fast`, opacity or background only
- No bouncy or elastic easing. `ease-out` everywhere.
- No spinners for loading — use a subtle pulse on placeholder content, or a quiet progress indication
- Respect `prefers-reduced-motion`: disable all non-essential motion when set

The one motion moment: the self-linting headline on the landing page (it types, squiggles a typo and fixes it, once, and honors `prefers-reduced-motion`). The report has no animation of its own. Don't re-animate on every interaction.

---

## 6. Components

Baseline styling for the core primitives. Build on shadcn/ui, themed to these tokens.

### Buttons

```
Primary:   accent background, white text, --radius-md, --space-2/--space-4 padding
Secondary: transparent background, --border-default border, --text-primary
Ghost:     transparent, no border, --text-secondary, background on hover
```

All buttons use monospace, `--weight-medium`, `--text-sm`. Focus state: 2px accent ring with 2px offset. No uppercase (uppercase buttons feel shouty).

### Inputs

Background `--bg-surface`, 1px `--border-default`, `--radius-sm`. Focus: border shifts to accent + subtle accent ring. Placeholder text in `--text-tertiary`. Monospace for inputs that take technical content (URLs, keywords); sans for free text.

### Cards & panels

Background `--bg-surface`, 1px `--border-subtle`, `--radius-lg`, `--space-6` padding. No shadow. Optional monospace uppercase eyebrow label at top.

### Status dots

8px circle in the relevant status color. Always paired with a tooltip or adjacent label explaining what it means. Never a status dot alone with no explanation.

### Tables

Monospace for all cells. Header row in `--text-xs` uppercase mono, `--text-tertiary`. Rows separated by 1px `--border-subtle`. Selected/hover row gets `--accent-subtle` background. Tabular-nums on any numeric column.

### Code / JSON display

`--bg-elevated` background, `--radius-md`, monospace, `--text-sm`. Subtle syntax coloring using the status palette (keys in `--text-secondary`, strings in `--status-good`, etc.) — restrained, not a full rainbow theme.

---

## 7. Where the creativity lives — small details

Per your direction, this is where Cvlinter's personality shows. Not in motion, not in decoration — in the details a careful user notices. Each of these is optional; use them where they fit, skip them where they'd feel forced.

### Copy voice

The single biggest personality lever. Write like a precise, warm senior engineer. Plain English, never marketing-speak, occasionally dry.

- **Loading:** not "Loading..." but something specific and calm — "Reading your CV the way an ATS would…" / "Extracting fields…"
- **Errors:** clear, non-blaming, actionable — "That file didn't parse. It might be a scanned image rather than text — try a text-based PDF." Never "Error 400" or "Something went wrong!"
- **Buttons:** verbs that say exactly what happens — "Show me what the ATS sees", "Rewrite in your voice" (later). Not "Submit", "Analyze", "Go".
- Avoid exclamation marks almost entirely. Calm confidence doesn't shout.

### Empty states

The upload screen before a file is dropped is prime real estate. Instead of a bare drop zone:
- A short line setting expectations in the warm-precise voice: "Drop your CV. We'll show you exactly what an applicant tracking system extracts from it — including the parts it gets wrong."
- A faded preview of what's coming (a ghosted example of the side-by-side view)
- Keep it calm and inviting, not busy

### Micro-details worth including

- **Tabular, aligned numbers everywhere** — small thing, but engineers notice when numbers don't align in columns. Always `tabular-nums`.
- **File name shown in monospace** once uploaded, with a subtle file-type badge (`PDF` / `DOCX`) in mono uppercase.
- **A quiet keyboard hint** — e.g. pressing `?` shows shortcuts (even if minimal today). Signals "this is a tool for people who use tools."
- **Honest timestamps / versions** — if you show a scoring version or a "parsed at" time, monospace it and make it precise. Precision reads as trustworthy.
- **Considered selection color** — when a user selects text, use `--accent-subtle` as the selection background. Most sites leave the default browser blue; overriding it is a tiny detail that makes the product feel finished.

### Easter eggs — one, maybe

Per "no jokes, don't overdo it": at most one small easter egg, and it should be dry and on-theme rather than funny. A candidate: if a CV parses with zero mis-parses (rare, genuinely well-formatted), a quiet mono line — "Cleanly parsed. Your formatting is doing its job." That's celebratory without confetti, on-brand, and rewards the rare well-built CV. That's the ceiling for playfulness. Don't add more.

---

## 8. Accessibility (non-negotiable)

- Contrast: all text meets WCAG AA (4.5:1 for body, 3:1 for large text). The warm neutrals are tuned to pass — verify if you adjust them.
- Focus: every interactive element has a visible focus state (the accent ring). Never remove focus outlines without replacing them.
- Motion: honor `prefers-reduced-motion`.
- Color independence: never rely on color alone. Mis-parses are red AND have an annotation. Status dots are colored AND have labels/tooltips.
- Keyboard: everything reachable and operable by keyboard. This also serves the "tool for tool-users" personality.
- Both themes meet contrast independently — don't design for dark and assume light inherits it.

---

## 9. Quick reference — the rules that matter most

If you internalize only a handful of things:

1. **Warm neutrals (stone), not cool (slate).** This is most of the warmth.
2. **Monospace for labels and values; sans for sentences.** This is the terminal energy without the coldness.
3. **One accent (warm amber), used for ~5% of any screen, never more.**
4. **Borders and background shifts for elevation, not shadows.**
5. **Both themes are first-class — design them together.**
6. **Creativity lives in copy and small details, not motion or decoration.**
7. **Numbers are always monospace and tabular-aligned.**
8. **When in doubt, remove it.** Restraint is the aesthetic.

---

## Implementation note

When handing this to Claude Code, provide it as the design reference alongside CLAUDE.md. Ask it to first generate the two theme token sets (as CSS variables and a Tailwind config extension), then build components against the tokens. Verify the parser-preview mis-parse highlighting looks right in BOTH themes before moving on — that's the one screen where the color system does real work, and it's easy to get right in dark and wrong in light.
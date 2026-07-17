import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Methodology — Cvlinter",
  description:
    "Exactly how the Cvlinter parse score is calculated. Every component, weight, and rule.",
};

/* This page mirrors api/app/services/score.py (parse-score/v2) verbatim.
   If a constant changes there, it changes here in the same commit. */

const SEVERITY_BASE = [
  [
    "error",
    "55%",
    "the parser got this factually wrong (a misread skill, a swapped field)",
  ],
  [
    "warning",
    "22%",
    "worth double-checking (missing dates, a low-confidence read)",
  ],
  ["info", "5%", "a quiet note (minor normalization oddities)"],
] as const;

const SECTION_WEIGHTS = [
  ["experience", 40],
  ["skills", 25],
  ["contact", 20],
  ["education", 15],
  ["projects", 10],
] as const;

const GRADE_BANDS = [
  ["A", "90–100"],
  ["B", "75–89"],
  ["C", "60–74"],
  ["D", "40–59"],
  ["F", "0–39"],
] as const;

function Eyebrow({ children }: { children: React.ReactNode }) {
  return (
    <h2 className="mb-3 mt-12 font-mono text-xs uppercase tracking-[0.02em] text-ink-faint">
      {children}
    </h2>
  );
}

export default function MethodologyPage() {
  return (
    <main className="mx-auto w-full max-w-2xl flex-1 px-6 py-16">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">
          How the parse score is calculated
        </h1>
        <p className="mt-3 leading-relaxed text-ink-soft">
          The parse score measures one thing: how well your CV survives being
          read by an applicant tracking system. It is not a judgment of your
          experience, your writing, or your fit for any role — a brilliant CV in
          a layout that parsers mangle scores low, and that&apos;s the point.
        </p>
        <p className="mt-3 font-mono text-xs text-ink-faint">
          method version: parse-score/v2
        </p>
      </header>

      <Eyebrow>The mechanics</Eyebrow>
      <p className="leading-relaxed text-ink-soft">
        We run your CV through the same commercial parsing engine that powers
        real ATSs, then inspect the result for likely mis-parses. Each finding
        becomes a visible signal in the preview — and each signal does a
        measured amount of damage to the section it belongs to. The score is
        nothing but a roll-up of the signals you can already see; there are no
        hidden factors. Three rules determine how much damage a signal does.
      </p>

      <Eyebrow>1 · Base damage by severity</Eyebrow>
      <table className="w-full font-mono text-sm">
        <thead>
          <tr className="text-left text-xs uppercase tracking-[0.02em] text-ink-faint">
            <th className="pb-2 font-medium">severity</th>
            <th className="pb-2 font-medium">base damage</th>
            <th className="pb-2 font-medium">meaning</th>
          </tr>
        </thead>
        <tbody>
          {SEVERITY_BASE.map(([severity, damage, meaning]) => (
            <tr key={severity} className="border-t border-line">
              <td className="py-2 pr-4 align-top">{severity}</td>
              <td className="py-2 pr-4 align-top tabular-nums">−{damage}</td>
              <td className="py-2 font-sans text-ink-soft">{meaning}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        Base damage is the share of a section&apos;s score a signal removes if
        it affects the whole section. These values are chosen judgment calls,
        not yet derived from data — we say so here, and we&apos;re calibrating
        them against a corpus of real engineering CVs.
      </p>

      <Eyebrow>2 · Coverage scaling</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        A problem on one item out of many hurts less than a problem across the
        whole section: one undated role out of five does one-fifth of the base
        damage, so fixing four of five undated roles visibly moves your score.
        The divisor is capped at 10 — keyword-search damage is absolute (a
        recruiter searching the one skill that was misread gets zero hits), so a
        long skills list can&apos;t dilute a real misread to nothing.
      </p>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        Signals that carry the parser&apos;s own confidence scale with it: a
        read the parser was only 40% sure of does about 1.35× the damage of one
        just under the 75% flag threshold.
      </p>

      <Eyebrow>3 · Diminishing returns</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        Damage compounds multiplicatively: each signal removes its share of what{" "}
        <em>remains</em>, so a section&apos;s score is{" "}
        <span className="font-mono text-ink">100 × ∏(1 − damage)</span>. Two
        whole-section errors leave ~20, three leave ~9 — a section degrades
        toward a floor instead of slamming into zero, so the score keeps
        discriminating between bad and worse, and improvements always register.
      </p>

      <Eyebrow>Empty sections</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        If the parser extracts nothing for a core section, we check the raw
        extracted text for that section&apos;s heading. If the heading is there
        but the content didn&apos;t parse, that&apos;s the most serious failure
        we can detect and the section loses 95% of its score. If the CV
        genuinely doesn&apos;t have the section — a new grad with no work
        history isn&apos;t a parse failure — it&apos;s excluded from the roll-up
        entirely and noted as an advisory instead. Projects are always optional.
      </p>

      <Eyebrow>Section weights</Eyebrow>
      <table className="w-full font-mono text-sm">
        <tbody>
          {SECTION_WEIGHTS.map(([section, weight]) => (
            <tr key={section} className="border-t border-line">
              <td className="py-2 pr-4">{section}</td>
              <td className="py-2 tabular-nums">{weight}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        The overall score is the weighted average of section scores, with
        weights rescaled over the sections your CV actually has. Experience
        weighs most because it&apos;s what recruiters search; contact matters
        because a mis-parsed email means no reply at all.
      </p>

      <Eyebrow>Grades (provisional)</Eyebrow>
      <table className="w-full font-mono text-sm">
        <tbody>
          {GRADE_BANDS.map(([grade, range]) => (
            <tr key={grade} className="border-t border-line">
              <td className="py-2 pr-4">{grade}</td>
              <td className="py-2 tabular-nums">{range}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        These bands are provisional round numbers. Once enough real CVs have
        been scored, we&apos;ll set them where they mean something (&quot;B =
        parses cleanly enough that a recruiter sees the real CV&quot;) and bump
        the method version. We&apos;d rather admit that than present arbitrary
        thresholds as science.
      </p>

      <Eyebrow>What the signals detect</Eyebrow>
      <ul className="space-y-2 text-sm leading-relaxed text-ink-soft">
        <li>
          <span className="font-mono text-ink">missing essentials</span> — no
          name or email (error), no phone (warning), no location (note).
        </li>
        <li>
          <span className="font-mono text-ink">field swaps</span> — an employer
          that reads like a job title, or a title that reads like a company
          name.
        </li>
        <li>
          <span className="font-mono text-ink">
            missing dates & empty entries
          </span>{" "}
          — undated roles or education, roles with no bullet points.
        </li>
        <li>
          <span className="font-mono text-ink">duplicated entries</span> — the
          same role or education entry appearing twice, whether your document
          lists it twice or the parser split one entry in two. A BS and MS from
          the same school, or a return stint at a company, are not flagged.
        </li>
        <li>
          <span className="font-mono text-ink">low parser confidence</span> —
          the engine itself reports how sure it is per field; anything under 75%
          is flagged with its confidence shown, and lower confidence does
          proportionally more damage.
        </li>
        <li>
          <span className="font-mono text-ink">misread skills</span> — the
          parser normalizes skills against a taxonomy, and sometimes replaces
          what you wrote with something else entirely (we&apos;ve seen Supabase
          become &quot;Subbase&quot; and GCP become &quot;Good Clinical
          Practices&quot;). Correct normalizations — acronym expansions, vendor
          prefixes, known synonyms — are not flagged.
        </li>
      </ul>

      <Eyebrow>Content lint — findings, never a grade</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        Alongside the parse signals, Cvlinter lints the CV&apos;s substance —
        and deliberately does <em>not</em> score it. Parseability is measurable,
        so it gets a number; writing quality is a judgment, and a standalone
        &quot;content: 62/100&quot; is exactly the fictional ATS number this
        tool exists to counter. Content lint therefore aggregates the way a code
        linter does: a tally of specific, itemized findings (&quot;3 things to
        fix, 5 to consider&quot;), each traceable to a specific bullet.{" "}
        <span className="font-mono">to fix</span> means a recruiter-visible
        weakness; <span className="font-mono">to consider</span> is a convention
        worth knowing about.
      </p>
      <ul className="mt-3 space-y-2 text-sm leading-relaxed text-ink-soft">
        <li>
          <span className="font-mono text-ink">weak openers</span> — bullets
          starting with &quot;Responsible for&quot;, &quot;Worked on&quot;,
          &quot;Helped&quot;… — responsibility phrasing, not impact.
        </li>
        <li>
          <span className="font-mono text-ink">no measurable outcome</span> — a
          role where no bullet contains a single number, percentage, or amount.
        </li>
        <li>
          <span className="font-mono text-ink">bullet length</span> — over 45
          words (stops being skimmable) or fragment-short.
        </li>
        <li>
          <span className="font-mono text-ink">first person</span> —
          &quot;I&quot;/&quot;my&quot;; CV convention is implied first person.
        </li>
        <li>
          <span className="font-mono text-ink">skills coherence</span> — both
          directions: skills listed but demonstrated in no bullet, and software
          evidenced in bullets but missing from the skills section.
        </li>
        <li>
          <span className="font-mono text-ink">summary</span> — buzzword
          self-description (&quot;passionate&quot;,
          &quot;results-driven&quot;…), over-long summaries, first person. We
          lint the summary you wrote; we never generate one for you.
        </li>
        <li>
          <span className="font-mono text-ink">format</span> — more than 2
          pages; an apparent two-column layout (parses fine in some ATSs, badly
          in others). A <em>scanned</em> CV is flagged in the parse lane
          instead: OCR genuinely degrades extraction.
        </li>
      </ul>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        Three further rules are judgment calls no regex can make, so — when
        enabled — a small language model classifies each bullet against them:{" "}
        <span className="font-mono text-ink">responsibility-phrasing</span>{" "}
        (describes a duty, not an outcome, beyond just a weak opener),{" "}
        <span className="font-mono text-ink">vague-claim</span> (an achievement
        asserted with no number, scale, or specifics), and{" "}
        <span className="font-mono text-ink">tense-inconsistent</span>. The
        model classifies only: its output schema has no field for suggested
        text, so it structurally cannot rewrite anything you wrote. One batched
        call per CV, cached, and if it fails you simply get the deterministic
        findings alone.
      </p>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        Content findings never affect the parse score — that&apos;s enforced in
        code, not by policy. The wordlists behind these rules are early and
        under review by a working tech recruiter. The one place a
        content-adjacent number is honest is relative to a specific job
        description — that&apos;s the JD match, below.
      </p>

      <Eyebrow>JD match — the one honest number</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        Paste a job posting and we extract its concrete requirements (at most 12
        — technologies, kinds of experience, responsibilities; boilerplate
        ignored) and classify each one against your CV:
      </p>
      <ul className="mt-3 space-y-2 text-sm leading-relaxed text-ink-soft">
        <li>
          <span className="font-mono text-ink">evidenced</span> — a bullet shows
          you actually doing it. The bullet is quoted as the receipt. Semantic
          matches count; stretch matches are instructed away and a hard rule
          backs that up: a requirement can only be &quot;evidenced&quot; by a
          work or project bullet.
        </li>
        <li>
          <span className="font-mono text-ink">mentioned</span> — it appears
          only in your skills list or summary. Claimed, never shown; a
          skills-list entry can never count as evidence. That rule is enforced
          in code after the model answers, not left to the model.
        </li>
        <li>
          <span className="font-mono text-ink">missing</span> — nothing in the
          CV supports it. We say so plainly.
        </li>
      </ul>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        The headline — &quot;you evidence 6 of 10 requirements&quot; — counts
        only <span className="font-mono">evidenced</span>. It&apos;s defensible
        precisely because it&apos;s anchored to one concrete posting; it is not
        a general quality score, and the same CV will legitimately score
        differently against different roles. A missing requirement is not an
        instruction to add keywords: the classifier&apos;s output schema has no
        field for suggested wording, so keyword advice structurally cannot come
        out of it. (Method version:{" "}
        <span className="font-mono text-ink">jd-match/v1</span>, same small
        language model as the lint rules, deterministic settings, cached.)
      </p>

      <Eyebrow>The fix flow — your words, tightened</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        Findings can be fixed without us writing your CV for you. For a flagged
        bullet we ask what you actually did; a language model then tightens your
        bullet using <em>only</em> the material in it and your answers. The
        guardrails are structural: the output schema is a single revised
        sentence, and a code-side fact guard rejects any suggestion containing a
        number that doesn&apos;t appear in your own words — before you ever see
        it. Nothing is applied without your explicit approval, and nothing you
        type is stored. (Method version:{" "}
        <span className="font-mono text-ink">fix-flow/v1</span>.)
      </p>

      <Eyebrow>The ATS-safe export — one template, forever</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        The export renders your CV — your parsed content plus the fixes you
        approved, nothing else — into a single deliberately classical layout:
        one column, embedded real text, plain uppercase headings. This is not a
        resume builder: there is exactly one template and no design options,
        because its only job is to parse cleanly. Your skills section is
        reproduced from your CV&apos;s own text, never from the parser&apos;s
        normalized skill list (which can invent terms you never wrote). The PDF
        is generated in memory and streamed to you; we keep nothing.
      </p>

      <Eyebrow>What we deliberately don&apos;t do</Eyebrow>
      <ul className="space-y-2 text-sm leading-relaxed text-ink-soft">
        <li>
          No quality grade. Content lint itemizes concrete findings; it never
          rolls them into a &quot;your CV is X/100&quot; judgment.
        </li>
        <li>No keyword-stuffing advice.</li>
        <li>
          No hidden factors — every signal&apos;s damage is itemized in the
          score card as the percentage of its section it removed.
        </li>
        <li>
          No storage: your CV is parsed in memory, discarded, and never used to
          train anything. To calibrate this method we record which checks fired
          and what the sections scored — counts only, never your CV&apos;s
          content.
        </li>
      </ul>

      <Eyebrow>Versioning</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        The score you see carries its method version (currently{" "}
        <span className="font-mono text-ink">parse-score/v2</span>). When
        weights or rules change, the version changes and this page is updated in
        the same release — a score is only meaningful if you can see the method
        that produced it.
      </p>
    </main>
  );
}

import type { Metadata } from "next";
import Link from "next/link";
import rules from "@/data/rules.json";

export const metadata: Metadata = {
  title: "CV guide",
  description:
    "How to write an engineering CV that survives an ATS, and how Cvlinter checks each rule. No keyword counting, no fake scores.",
};

/* The one public explanation: what makes a CV survive, mapped to the
   checks this tool actually runs, plus how the parse score is computed.
   Rules marked "checked" name a real lint/parse rule, and the score
   constants below are the ones in api/app/services/score.py — never claim
   a check or a number that doesn't exist in the codebase. When the scoring
   code changes, this page changes in the same release. */

const SEVERITY_BASE = [
  [
    "error",
    "55%",
    "the parser got this factually wrong (a swapped field, a lost section)",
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

function Eyebrow({ children }: { children: React.ReactNode }) {
  return (
    <h2 className="mb-3 mt-12 font-mono text-xs uppercase tracking-[0.02em] text-ink-faint">
      {children}
    </h2>
  );
}

function RuleChip({ rule }: { rule: string }) {
  return (
    <span className="ml-1.5 whitespace-nowrap rounded-sm border border-line px-1.5 py-0.5 font-mono text-xs tracking-[0.02em] text-ink-faint">
      checked: {rule}
    </span>
  );
}

function Convention() {
  return (
    <span className="ml-1.5 whitespace-nowrap rounded-sm border border-line px-1.5 py-0.5 font-mono text-xs tracking-[0.02em] text-ink-faint">
      convention
    </span>
  );
}

export default function GuidePage() {
  return (
    <main className="mx-auto w-full max-w-2xl flex-1 px-6 py-16">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">
          Writing a CV that survives
        </h1>
        <p className="mt-3 leading-relaxed text-ink-soft">
          Best practices for engineering CVs, and how each one is checked
          against your real CV. Many of these conventions come from the
          excellent{" "}
          <a
            href="https://www.reddit.com/r/EngineeringResumes/wiki/index/"
            className="text-accent hover:text-accent-hover"
          >
            r/EngineeringResumes wiki
          </a>
          , which is worth reading in full.
        </p>
      </header>

      <Eyebrow>How most &quot;AI resume scores&quot; work</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        The resume tools that charge monthly for &quot;AI optimization&quot;
        mostly do one thing: parse your CV to text, parse the job description to
        text, count the overlapping keywords, and sell the overlap back to you
        as a score. A &quot;95% match&quot; means your CV contains most of the
        posting&apos;s words. Nothing about whether your experience is real,
        relevant, or readable. Worse, the advice that falls out of that number
        is always the same: stuff more keywords in. Recruiter-side screening
        keeps getting better at flagging exactly that.
      </p>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        Cvlinter deliberately doesn&apos;t work that way, and the differences
        are checkable:
      </p>
      <ul className="mt-3 space-y-2 text-sm leading-relaxed text-ink-soft">
        <li>
          <span className="font-mono text-ink">the parse score</span> measures
          the one thing you can measure: whether an ATS can extract your CV.
          Every lost point is itemized, and the whole method is{" "}
          <Link href="#score" className="text-accent hover:text-accent-hover">
            spelled out below
          </Link>
          .
        </li>
        <li>
          <span className="font-mono text-ink">content is never scored.</span>{" "}
          Writing quality is a judgment, so you get a findings tally, &quot;1
          thing to fix, 2 to consider&quot;, where every finding points at a
          specific bullet. No fictional &quot;your content is 62/100&quot;.
        </li>
        <li>
          <span className="font-mono text-ink">XYZ</span>: accomplished X,
          measured by Y, by doing Z. &quot;Cut p95 API latency 40%, measured in
          New Relic, by adding Redis caching and tightening the worst
          queries.&quot;
        </li>
        <li>
          <span className="font-mono text-ink">STAR</span>: situation, task,
          action, result. Better for interviews than bullets, but the R is
          non-negotiable either way.
        </li>
        <li>
          <span className="font-mono text-ink">CAR</span>: challenge, action,
          result. &quot;Facing 3× traffic growth, redesigned the pipeline on
          Kafka. 2M events a day, zero downtime.&quot;
        </li>
      </ul>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        The lint checks the failure modes of that discipline:
      </p>
      <ul className="mt-3 space-y-2 text-sm leading-relaxed text-ink-soft">
        <li>
          <span className="text-ink">Weak openers.</span> &quot;Responsible
          for&quot;, &quot;worked on&quot;, &quot;helped&quot;. Duty phrasing,
          not impact. Start with what you built, led, cut, shipped.
          <RuleChip rule="weak-opener" />
        </li>
        <li>
          <span className="text-ink">
            Responsibility beyond the first word.
          </span>{" "}
          A bullet can open strong and still describe a job description. Judged
          per bullet, by substance.
          <RuleChip rule="responsibility-phrasing" />
        </li>
        <li>
          <span className="text-ink">Roles with no numbers at all.</span> Scale,
          speed, money, users, hours saved. Anything countable makes the same
          claim credible.
          <RuleChip rule="no-metric" />
        </li>
        <li>
          <span className="text-ink">Claims without evidence.</span>{" "}
          &quot;Significantly improved performance&quot; asserts an achievement
          and proves nothing.
          <RuleChip rule="vague-claim" />
        </li>
        <li>
          <span className="text-ink">Over-long or fragmentary bullets.</span>{" "}
          Past ~45 words a bullet stops being skimmed; a four-word fragment
          spends a line saying nothing.
          <RuleChip rule="long-bullet" />
        </li>
        <li>
          <span className="text-ink">First person and tense drift.</span>{" "}
          Implied first person, past tense for finished work, present for
          current. Mixing them reads as unedited.
          <RuleChip rule="first-person" />
        </li>
        <li>
          <span className="text-ink">
            End bullets with periods, consistently.
          </span>{" "}
          Either convention is fine; mixing them isn&apos;t.
          <Convention />
        </li>
      </ul>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        When a bullet is flagged, the fix flow asks what you actually did and
        tightens <em>your</em> answer. Suggestions use only your own material,
        and any invented number is rejected automatically before you see it. We
        don&apos;t write bullets for you; a generated achievement is a lie with
        good grammar.
      </p>

      <Eyebrow>The summary (if you have one)</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        Convention says skip the summary unless you&apos;re changing careers or
        past ~10 years of experience. Your bullets should carry the story. If
        you keep one: two or three tight sentences of verifiable fact (years,
        stack, scale, domain), no adjectives a recruiter can&apos;t check.
        &quot;Passionate, results-driven team player&quot; spends your most
        expensive line saying nothing.
        <RuleChip rule="summary-buzzword" />
        <RuleChip rule="summary-length" />
      </p>

      <Eyebrow>Skills that hold up</Eyebrow>
      <ul className="mt-3 space-y-2 text-sm leading-relaxed text-ink-soft">
        <li>
          <span className="text-ink">
            Every listed skill should be demonstrated somewhere.
          </span>{" "}
          A skills section is receipts for the bullets. A recruiter can&apos;t
          verify a skill no experience shows.
          <RuleChip rule="skill-unevidenced" />
        </li>
        <li>
          <span className="text-ink">
            And the reverse: tech you actually used belongs in the list.
          </span>{" "}
          Keyword filters usually search the skills section; tools that live
          only in prose can be missed.
          <RuleChip rule="skill-unlisted" />
        </li>
        <li>
          <span className="text-ink">Plain comma-separated lists</span> under
          simple category labels parse best. We verified against the live engine
          that decorative separators and inline category labels create phantom
          terms.
          <Convention />
        </li>
        <li>
          <span className="text-ink">
            Don&apos;t rewrite skills to please one parser.
          </span>{" "}
          Every parser files skills under its own names. Ours has filed
          &quot;LLMs&quot; as &quot;LMMS&quot; and &quot;Vercel&quot; as
          &quot;Linux Kernel&quot;. Most ATSs search the words you wrote, so a
          correct name is the right name, and we never count a rename against
          you.
        </li>
      </ul>

      <h2
        id="score"
        className="mb-3 mt-12 scroll-mt-6 font-mono text-xs uppercase tracking-[0.02em] text-ink-faint"
      >
        How the parse score is calculated
      </h2>
      <p className="text-sm leading-relaxed text-ink-soft">
        The parse score measures one thing: how well your CV survives being read
        by an applicant tracking system. It is not a judgment of your
        experience, your writing, or your fit for any role. A brilliant CV in a
        layout that parsers mangle scores low, and that&apos;s the point. We run
        your file through the same commercial engine real ATSs use, then inspect
        the result for likely mis-parses. Each finding does a measured amount of
        damage to the section it belongs to; the score is nothing but a roll-up
        of the findings you can already see.
      </p>
      <table className="mt-4 w-full font-mono text-sm">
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
      <ul className="mt-4 space-y-2 text-sm leading-relaxed text-ink-soft">
        <li>
          <span className="font-mono text-ink">coverage scaling</span>: a
          problem on one item out of many hurts less than one across a whole
          section, so fixing four of five undated roles visibly moves the score.
          The divisor caps at 10, so a long section can&apos;t dilute a real
          problem to nothing.
        </li>
        <li>
          <span className="font-mono text-ink">diminishing returns</span>: each
          finding removes its share of what <em>remains</em>, so a section
          scores <span className="font-mono">100 × ∏(1 − damage)</span>. It
          degrades toward a floor instead of slamming to zero, which keeps the
          number discriminating between bad and worse.
        </li>
        <li>
          <span className="font-mono text-ink">empty sections</span>: if a
          section&apos;s heading is in your raw text but nothing parsed out of
          it, that&apos;s the worst failure we can detect and the section loses
          95%. If your CV genuinely doesn&apos;t have the section, it&apos;s
          excluded from the roll-up and noted instead. Projects counts here too:
          a projects heading with nothing under it is a parse failure, and no
          projects heading at all is simply not scored.
        </li>
        <li>
          <span className="font-mono text-ink">
            your skills, not inferred ones
          </span>
          : whether you have a skills section is judged by the section{" "}
          <em>you wrote</em>, not by the keywords the parser infers from your
          prose. A CV with no skills section gets no skills score, because the
          alternative is scoring you on a list you never wrote. It&apos;s the
          same rule the export follows when it refuses to invent a skills
          section. Once you have one, it loses points only if the parser fails
          to read it: how a parser renames individual skills is its quirk, not
          your mistake.
        </li>
        <li>
          <span className="font-mono text-ink">no letter grades</span>: plain
          numbers out of 100, overall and per section. Letters added a second
          scale to learn without adding information.
        </li>
      </ul>
      <p className="mt-4 text-sm leading-relaxed text-ink-soft">
        Section weights, rescaled over the sections your CV actually has:{" "}
        {SECTION_WEIGHTS.map(([section, weight], i) => (
          <span key={section}>
            {i > 0 ? ", " : ""}
            <span className="font-mono text-ink">{section}</span> {weight}
          </span>
        ))}
        . Experience weighs most because it&apos;s what recruiters search;
        contact matters because a mis-parsed email means no reply at all. The
        severity numbers are chosen judgment calls, not yet derived from data,
        and we&apos;re calibrating them against real CVs. Every score carries
        its method version, and when the weights or rules change, the version
        changes and this page changes with it.
      </p>

      <Eyebrow>What we deliberately don&apos;t do</Eyebrow>
      <ul className="space-y-2 text-sm leading-relaxed text-ink-soft">
        <li>
          <span className="font-mono text-ink">No quality grade.</span> Content
          findings are itemized; they never roll into a &quot;your CV is
          X/100&quot; judgment, and they never touch the parse score.
        </li>
        <li>
          <span className="font-mono text-ink">No keyword advice.</span> No rule
          here tells you to insert a term to satisfy a filter. Matching a CV
          against a specific posting is a feature we&apos;re still building, and
          when it lands a requirement will only count as evidenced if one of
          your bullets shows you doing it.
        </li>
        <li>
          <span className="font-mono text-ink">No rewriting in your name.</span>{" "}
          Suggestions compose only from your own words and answers, a fact guard
          rejects any number you didn&apos;t state, and nothing applies without
          your approval.
        </li>
        <li>
          <span className="font-mono text-ink">No invented sections.</span> The
          ATS-safe export renders your parsed content plus the fixes you
          approved: one classical template, your skills section reproduced from
          your CV&apos;s own text, and no skills section at all if your CV
          didn&apos;t have one. It targets your CV&apos;s own page count and
          never drops content to get there.
        </li>
        <li>
          <span className="font-mono text-ink">No storage.</span> Your CV is
          parsed in memory, discarded, and never used to train anything. We log
          which checks fired and what the sections scored: counts only, never
          your CV&apos;s content. The{" "}
          <Link href="/privacy" className="text-accent hover:text-accent-hover">
            privacy page
          </Link>{" "}
          lists every service that touches your file.
        </li>
      </ul>

      <h2
        id="job-match"
        className="mb-3 mt-12 scroll-mt-6 font-mono text-xs uppercase tracking-[0.02em] text-ink-faint"
      >
        How job match works
      </h2>
      <p className="text-sm leading-relaxed text-ink-soft">
        Paste a job post and we list what it asks for, then put each item in one
        of four groups:
      </p>
      <ul className="mt-4 space-y-2 text-sm leading-relaxed text-ink-soft">
        <li>
          <span className="text-ink">You have it</span>: a line from your work
          or projects shows you doing it. We show that line.
        </li>
        <li>
          <span className="text-ink">Close match</span>: you&apos;ve used
          something similar, like Google Cloud when they ask for AWS. We show
          the line from your work that says so.
        </li>
        <li>
          <span className="text-ink">Listed, not shown</span>: it&apos;s in your
          skills list or summary, but no line from your work shows you using it.
        </li>
        <li>
          <span className="text-ink">Not in your CV</span>: nothing mentions it.
        </li>
      </ul>
      <p className="mt-4 text-sm leading-relaxed text-ink-soft">
        An AI model reads the post and sorts the items, and our code then checks
        every answer against your CV. A match needs a real line behind it, or it
        moves down a group. It never suggests words to add: if something is
        missing, the honest fix is experience, not a keyword.
      </p>

      <h2
        id="rules"
        className="mb-3 mt-12 scroll-mt-6 font-mono text-xs uppercase tracking-[0.02em] text-ink-faint"
      >
        Every check, in fix order
      </h2>
      <p className="text-sm leading-relaxed text-ink-soft">
        All {rules.length} of them, generated from the same catalog the report
        runs, so this list can&apos;t drift from the code. The order is the
        order the report tells you to fix things in: a field the ATS read wrong
        outranks a bullet that reads a little long.{" "}
        <span className="font-mono text-ink">parse</span> means the machine
        couldn&apos;t read it and it costs score;{" "}
        <span className="font-mono text-ink">content</span> means it reads fine
        but says less than it could, and never touches the score.
      </p>
      <ol className="mt-4 space-y-4">
        {rules.map((rule) => (
          <li key={rule.id} className="border-t border-line pt-3">
            <div className="flex flex-wrap items-baseline gap-x-2">
              <span className="w-14 shrink-0 font-mono text-xs text-ink-faint">
                {rule.lane}
              </span>
              <span className="font-mono text-sm text-ink">{rule.title}</span>
              <span className="font-mono text-xs text-ink-faint">
                cvlinter({rule.id})
              </span>
            </div>
            <p className="mt-1 text-sm leading-relaxed text-ink-soft">
              {rule.why}
            </p>
            {rule.bad && (
              <p className="mt-1.5 font-mono text-xs leading-relaxed text-ink-faint">
                <span className="text-error">before</span> {rule.bad}
              </p>
            )}
            <p className="mt-0.5 font-mono text-xs leading-relaxed text-ink-soft">
              <span className="text-good">after</span> {rule.good}
            </p>
          </li>
        ))}
      </ol>

      <Eyebrow>Using a chatbot instead</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        You can get useful CV feedback for free by pasting your CV into any
        capable chatbot with a good prompt. Try it. Two things it can&apos;t
        show you, because it never sees them: what an ATS{" "}
        <em>actually extracts</em> from your specific file (layout survives or
        it doesn&apos;t. That&apos;s a parser question, not a language
        question), and whether its rewriting drifted from what you can defend in
        an interview. That second one matters: generic AI rewrites are exactly
        what recruiter-side screening is learning to flag. Everything here
        checks your real file against a real parsing engine, and never puts a
        claim in your mouth.
      </p>

      <p className="mt-12 text-sm leading-relaxed text-ink-soft">
        <Link href="/" className="text-accent hover:text-accent-hover">
          Parse your CV
        </Link>{" "}
        to see all of this against your own file. Nothing is stored. If a check
        misfires or the parser mangles something,{" "}
        <Link href="/contact" className="text-accent hover:text-accent-hover">
          tell us
        </Link>
        : that is how the detection gets better.
      </p>
    </main>
  );
}

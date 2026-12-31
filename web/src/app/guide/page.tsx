import type { Metadata } from "next";
import Link from "next/link";
import payTable from "@/data/pay-table.json";
import rules from "@/data/rules.json";
import { inlineAction } from "@/components/ui/styles";

export const metadata: Metadata = {
  title: "How it works",
  description:
    "How Cvlinter reads your CV, finds problems, estimates pay and matches you to a job. No keyword counting, no made-up scores.",
};

/* The one public explanation of every number and check this tool shows.
   Built to be read in a minute: the overview table first, details below.
   Every number here is the one in the code (api/app/checks/score.py,
   api/app/match/readiness.py, web/src/lib/pay.ts). When that code
   changes, this page changes in the same release.

   Plain words only: say "read", not "parse"; "problem", not "finding". */

// Mirrors MIN_ANSWERS in api/scripts/build_pay_table.py.
const MIN_PAY_ANSWERS = 30;
const MIN_COUNTRY_ANSWERS = 40;
const US_STATES = payTable.countries.US.states;
// a state's factor as a distance from the national level: 1.28 -> "28%"
const pct = (factor: number) => `${Math.round(Math.abs(factor - 1) * 100)}%`;

// How the rule list labels its two kinds of check.
const KIND_LABEL: Record<string, string> = {
  parse: "reading",
  content: "writing",
};

const OVERVIEW = [
  {
    what: "Read score",
    get: "Whether hiring software reads your CV the way you wrote it, out of 100.",
    how: "Your file goes through real CV-reading software. Each thing it gets wrong costs points.",
    href: "#score",
  },
  {
    what: "Problems",
    get: "Lines to fix: typos, weak bullets, missing numbers. Some have a one-click fix.",
    how: "A list, never a grade. Writing problems never change the score.",
    href: "#writing",
  },
  {
    what: "Pay range",
    get: "What to aim for in your next job.",
    how: "Developer survey data for your country and years, plus a job-switch raise.",
    href: "#pay",
  },
  {
    what: "Job match",
    get: "What a job asks for, what you have, a 0 to 10 readiness estimate, and what to do next.",
    how: "An AI sorts the asks. Our code checks every answer against your CV.",
    href: "#job-match",
  },
] as const;

const NEVER = [
  ["We never write for you.", "You edit your own lines."],
  ["No keyword advice.", "A gap is fixed with experience, not a word."],
  ["No grade for your writing.", "Problems are listed one by one."],
  ["We don't store your CV.", "It's read in memory, then thrown away."],
] as const;

const PROBLEM_SIZES = [
  ["Big", "−55%", "Read wrong: a job title in the company slot, a lost line"],
  ["Medium", "−22%", "Worth checking: missing dates, missing phone"],
  ["Small", "−5%", "A minor note"],
] as const;

const SECTION_WEIGHTS = [
  ["Experience", "40", "What recruiters search most"],
  ["Skills", "25", "Only the skills section you wrote"],
  ["Contact", "20", "A misread email means no reply"],
  ["Education", "15", ""],
  ["Projects", "10", ""],
] as const;

const WRITING = [
  [
    "Weak opener",
    "Responsible for the checkout page",
    "Rebuilt the checkout page, cutting drop-off 12%",
  ],
  [
    "No numbers",
    "Improved API performance",
    "Cut p95 latency from 210ms to 130ms",
  ],
  [
    "Claim with no proof",
    "Greatly improved reliability",
    "Took uptime from 99.5% to 99.95%",
  ],
  ["Uses “I”", "I designed the test framework", "Designed the test framework"],
  ["Typo", "Sofware engineer", "Software engineer"],
] as const;

const GROUPS = [
  ["You have it", "A work line shows you doing it", "100%"],
  ["Close match", "You used something similar (Google Cloud for AWS)", "60%"],
  ["Listed, not shown", "Only your skills list or summary names it", "40%"],
  ["Not in your CV", "Nothing mentions it", "0%"],
] as const;

const TAILORING = [
  ["Move", "Puts the line this job cares about most first in its job."],
  ["Cut", "Removes a bullet nothing in the post points at."],
  ["Edit", "Opens a line where you may have used a tool. You write it."],
] as const;

const PAY = [
  [
    "From the survey",
    "Top quarter of developers in your country with your years, up to +40%",
  ],
  ["From your current pay", "Your pay plus 25% to 40%"],
  [
    "No experience yet",
    "A first job: the better half of what developers in their first two years earn in your country, no switch raise",
  ],
  [
    "US state",
    `Your state's developer pay against the US as a whole, from government wage data: California runs about ${pct(US_STATES.CA.factor)} above, Mississippi about ${pct(US_STATES.MS.factor)} below`,
  ],
  ["Big city", "London, Berlin, New York and similar add 10% to 15%"],
  [
    "Few answers",
    `Under ${MIN_PAY_ANSWERS} answers for your years: your country's answers across all years, scaled by how pay grows with experience in countries that have more`,
  ],
  [
    "Türkiye",
    "ASELSAN's 2026 engineer pay scale, 16 salaries a year, with private companies taken as 20% higher",
  ],
] as const;

const h2 = "mt-14 scroll-mt-6 text-lg font-semibold tracking-tight text-ink";
const th =
  "pb-2 pr-4 text-left font-mono text-xs font-medium uppercase tracking-[0.02em] text-ink-faint";
const td = "border-t border-line py-2 pr-4 align-top";

function Table({
  head,
  rows,
}: {
  head: readonly string[];
  rows: readonly (readonly string[])[];
}) {
  return (
    <table className="mt-4 w-full text-sm">
      <thead>
        <tr>
          {head.map((h) => (
            <th key={h} className={th}>
              {h}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row[0]}>
            {row.map((cell, i) => (
              <td
                key={i}
                className={`${td} ${i === 0 ? "font-medium text-ink" : "text-ink-soft"}`}
              >
                {cell}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export default function GuidePage() {
  return (
    <main className="mx-auto w-full max-w-2xl flex-1 px-6 py-16">
      <h1 className="text-2xl font-semibold tracking-tight">How it works</h1>
      <p className="mt-3 leading-relaxed text-ink-soft">
        Upload your CV and you get four things. Each one is explained below,
        with the exact numbers we use.
      </p>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        <span className="font-medium text-ink">
          Built for software engineers.
        </span>{" "}
        If your CV has no software title, computing degree or at least four
        programming skills, the report says its results may be off.
      </p>

      <table className="mt-6 w-full text-sm">
        <thead>
          <tr>
            <th className={th}>You get</th>
            <th className={th}>What it tells you</th>
            <th className={th}>How</th>
          </tr>
        </thead>
        <tbody>
          {OVERVIEW.map((row) => (
            <tr key={row.what}>
              <td className={`${td} whitespace-nowrap font-medium`}>
                <a href={row.href} className={inlineAction}>
                  {row.what}
                </a>
              </td>
              <td className={`${td} text-ink`}>{row.get}</td>
              <td className={`${td} text-ink-soft`}>{row.how}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <h2 className={h2}>What we never do</h2>
      <ul className="mt-3 space-y-1.5 text-sm text-ink-soft">
        {NEVER.map(([bold, rest]) => (
          <li key={bold}>
            <span className="font-medium text-ink">{bold}</span> {rest}
          </li>
        ))}
      </ul>

      <h2 id="ai-readers" className={h2}>
        AI reads CVs now. Does any of this still matter?
      </h2>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        <span className="font-medium text-ink">
          Reading matters as much as ever.
        </span>{" "}
        The AI screeners we could check (Greenhouse, Workday, HackerRank&apos;s
        open-source one) turn your file into plain text before the AI sees it.
        If that step loses a line or joins your bullets, the AI judges the
        broken version. That&apos;s why the report has a{" "}
        <span className="font-medium text-ink">plain text</span> tab: it shows
        the text a standard reader pulls from your file. See{" "}
        <a
          href="https://github.com/bilgedemirkaya/CVLinter/blob/main/docs/extraction-table.md"
          className="underline underline-offset-2 hover:text-ink"
        >
          what four readers pull from three made-up CVs
        </a>
        .
      </p>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        <span className="font-medium text-ink">Layout rules matter less.</span>{" "}
        Page count and bullet length were always about human readers, and they
        still are. We only note them. They never change the score.
      </p>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        <span className="font-medium text-ink">No AI score.</span>{" "}
        HackerRank&apos;s screener gave the same CV anywhere from 66 to 99 over
        repeated runs, so we don&apos;t predict one. What makes a CV read well
        for an AI screener is still an open question, and we&apos;re testing it.
      </p>

      <h2 id="score" className={h2}>
        Read score
      </h2>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        <span className="font-medium text-ink">One question:</span> does the
        software read your CV correctly? An{" "}
        <span className="font-medium text-ink">ATS</span> (applicant tracking
        system) is what companies use to collect applications. If it reads
        something wrong, a recruiter may never see it. The score doesn&apos;t
        judge your experience or your writing. The report leads with how many
        sections read cleanly (nothing in them cost a point); the 0 to 100 and
        each section&apos;s share are under &quot;details&quot;.
      </p>
      <Table head={["Problem", "Costs", "Example"]} rows={PROBLEM_SIZES} />
      <Table head={["Section", "Weight", "Why"]} rows={SECTION_WEIGHTS} />
      <ul className="mt-4 space-y-1.5 text-sm leading-relaxed text-ink-soft">
        <li>
          <span className="font-medium text-ink">One job of five</span> costs a
          fifth as much as all five. At most 10 items per section are counted.
        </li>
        <li>
          <span className="font-medium text-ink">Problems stack</span>, each
          taking its share of what&apos;s left:{" "}
          <span className="font-mono">100 × (1 − a) × (1 − b) …</span>
        </li>
        <li>
          <span className="font-medium text-ink">A lost section</span> (heading
          found, nothing read under it) costs 95%. A section you don&apos;t have
          isn&apos;t scored.
        </li>
        <li>
          <span className="font-medium text-ink">Bullets joined or cut:</span>{" "}
          we read the bullet lines in your file ourselves. If the reader returns
          them run together or cut in half, that&apos;s a big problem, and the
          writing checks skip those lines.
        </li>
        <li>
          <span className="font-medium text-ink">
            Our weights are a choice.
          </span>{" "}
          The costs and section weights above are our judgment, not yet measured
          against hiring outcomes.
        </li>
        <li>
          <span className="font-medium text-ink">Which reader:</span> Affinda,
          CV-reading software of the kind hiring systems use, reads your file.
          When it&apos;s busy or down, our own AI reader stands in and the
          report says so. It likely reads better than hiring software, so the
          score may flatter you.
        </li>
      </ul>

      <h2 id="writing" className={h2}>
        Problems
      </h2>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        Each problem points at one line. A good bullet says{" "}
        <span className="font-medium text-ink">
          what you did, what changed, and how you know
        </span>
        .
      </p>
      <Table head={["Problem", "Before", "After"]} rows={WRITING} />
      <ul className="mt-4 space-y-1.5 text-sm leading-relaxed text-ink-soft">
        <li>
          <span className="font-medium text-ink">Summary:</span> two or three
          sentences of facts (years, tools, scale). Skip &quot;passionate team
          player&quot;.
        </li>
        <li>
          <span className="font-medium text-ink">Skills:</span> plain lists with
          commas, under labels like &quot;Languages:&quot;. Show each skill in
          your work too.
        </li>
        <li>
          <span className="font-medium text-ink">One-click fixes</span> for
          typos and &quot;I&quot;. Everything else you edit yourself.
        </li>
      </ul>

      <h2 id="pay" className={h2}>
        Pay range
      </h2>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        <span className="font-medium text-ink">&quot;Aim for&quot;</span> is a
        goal for your next job, not an offer. Base salary only: no bonus or
        stock.
      </p>
      <Table head={["Based on", "Range"]} rows={PAY} />
      <p className="mt-4 text-sm leading-relaxed text-ink-soft">
        Data:{" "}
        <a href="https://survey.stackoverflow.co/" className={inlineAction}>
          Stack Overflow Developer Survey
        </a>{" "}
        2025 and 2026 (Open Database License), for countries with at least{" "}
        {MIN_COUNTRY_ANSWERS} answers and at least one experience band with{" "}
        {MIN_PAY_ANSWERS} of its own. US states:{" "}
        <a href="https://www.bls.gov/oes/" className={inlineAction}>
          BLS wage statistics
        </a>{" "}
        (public domain). The card shows how many answers its range rests on, and
        says when it&apos;s estimated. The switch raise is our rule of thumb.{" "}
        <span className="font-medium text-ink">
          Your pay stays in your browser.
        </span>
      </p>

      <h2 id="job-match" className={h2}>
        Job match
      </h2>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        Paste a job post. Each thing it asks for lands in one group, and{" "}
        <span className="font-medium text-ink">
          every match needs a real line from your CV
        </span>
        , checked by our code.
      </p>
      <Table head={["Group", "Means", "Readiness credit"]} rows={GROUPS} />
      <p className="mt-4 text-sm leading-relaxed text-ink-soft">
        <span className="font-medium text-ink">The count comes first:</span> how
        many asks you have, and how many are close. Behind &quot;details&quot;,
        the same table as a number from 0 to 10, with each ask earning the
        credit above and must-haves counting double. Both are estimates: the AI
        decides what the asks are and which group each lands in, so the same
        post can come out a little differently twice. Neither can see the
        company or the person reading.
      </p>
      <Table head={["Tailoring", "What it does"]} rows={TAILORING} />
      <ul className="mt-4 space-y-1.5 text-sm leading-relaxed text-ink-soft">
        <li>
          <span className="font-medium text-ink">Next steps:</span> for each
          gap, something to go and do, like a side project. Never something to
          write.
        </li>
        <li>
          <span className="font-medium text-ink">Pay:</span> the post&apos;s own
          range if it states one, else the typical range for its city.
        </li>
        <li>
          <span className="font-medium text-ink">Calculate again:</span> after
          you edit, see your new count next to the old one.
        </li>
        <li>
          <span className="font-medium text-ink">Latest title:</span> recruiter
          tools often filter on your latest job title only. If yours is a
          different kind of role, or more junior, than the job, we say so.
        </li>
        <li>
          <span className="font-medium text-ink">Interview prep:</span>{" "}
          questions an interviewer would ask about your lines that match the
          job, and scenarios for its gaps, each with what they&apos;re checking.
          No model answers: you prepare your own.
        </li>
      </ul>

      <h2 id="rules" className={h2}>
        Every check
      </h2>
      <details className="mt-3 text-sm">
        <summary className={`cursor-pointer ${inlineAction}`}>
          Show all {rules.length} checks, in the order to fix them
        </summary>
        <p className="mt-3 leading-relaxed text-ink-soft">
          <span className="font-mono text-ink">{KIND_LABEL.parse}</span>: the
          software read something wrong, lowers the score.{" "}
          <span className="font-mono text-ink">{KIND_LABEL.content}</span>:
          reads fine but could say more, never touches the score.{" "}
          <span className="font-mono text-ink">AI</span>: an AI judges it, so
          the same CV can get a different answer another day. Everything else is
          plain code: the same file always gets the same result.
        </p>
        <ol className="mt-4 space-y-4">
          {rules.map((rule) => (
            <li key={rule.id} className="border-t border-line pt-3">
              <div className="flex flex-wrap items-baseline gap-x-2">
                <span className="w-16 shrink-0 font-mono text-xs text-ink-faint">
                  {KIND_LABEL[rule.lane] ?? rule.lane}
                </span>
                <span className="font-medium text-ink">{rule.title}</span>
                <span className="font-mono text-xs text-ink-faint">
                  cvlinter({rule.id})
                </span>
                {rule.ai && (
                  <span className="font-mono text-xs text-accent">AI</span>
                )}
              </div>
              <p className="mt-1 leading-relaxed text-ink-soft">{rule.why}</p>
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
      </details>

      <p className="mt-14 text-sm leading-relaxed text-ink-soft">
        <Link href="/" className={inlineAction}>
          Check your CV
        </Link>
        . Something wrong?{" "}
        <Link href="/contact" className={inlineAction}>
          Tell us
        </Link>
        . The{" "}
        <Link href="/privacy" className={inlineAction}>
          privacy page
        </Link>{" "}
        lists every service that touches your file.
      </p>
    </main>
  );
}

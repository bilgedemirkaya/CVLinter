import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "CV guide",
  description:
    "How to write an engineering CV that survives an ATS — and exactly how Cvlinter checks each rule. No keyword-counting, no fake scores.",
};

/* The practices page: what makes a CV survive, mapped to the checks this
   tool actually runs. /methodology explains the mechanics; this page
   explains the craft. Rules marked "checked" name a real lint/parse rule —
   never claim a check that doesn't exist in the codebase. */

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
          Best practices for engineering CVs, and — because this is Cvlinter —
          exactly how each one is checked against your real CV. Many of these
          conventions come from the excellent{" "}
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
        posting&apos;s words — nothing about whether your experience is real,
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
          the one thing that is objectively measurable — whether an ATS can
          extract your CV — and every lost point is itemized. The full method is
          public on the{" "}
          <Link
            href="/methodology"
            className="text-accent hover:text-accent-hover"
          >
            methodology page
          </Link>
          .
        </li>
        <li>
          <span className="font-mono text-ink">content is never scored.</span>{" "}
          Writing quality is a judgment, so you get a findings tally — &quot;1
          thing to fix, 2 to consider&quot; — where every finding points at a
          specific bullet. No fictional &quot;your content is 62/100&quot;.
        </li>
        <li>
          <span className="font-mono text-ink">
            the JD match counts evidence, not keywords.
          </span>{" "}
          A requirement is only &quot;evidenced&quot; if one of your bullets
          shows you doing it — quoted back to you as the receipt. A skill that
          merely appears in your skills list is labeled what it is: mentioned,
          never shown. And a missing requirement is not an instruction to add
          keywords.
        </li>
      </ul>

      <Eyebrow>First, survive the parser</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        Before a human reads your CV, a parser does — and layout is where good
        CVs die. These are the rules the parse score enforces:
      </p>
      <ul className="mt-3 space-y-2 text-sm leading-relaxed text-ink-soft">
        <li>
          <span className="text-ink">Single column.</span> Multi-column layouts
          read fine to humans and scramble in many parsers — columns get
          interleaved or dropped.
          <RuleChip rule="two-column" />
        </li>
        <li>
          <span className="text-ink">Real text, never a scan.</span> An
          image-based PDF forces OCR, which genuinely degrades extraction — the
          single most damaging formatting mistake.
          <RuleChip rule="scanned-cv" />
        </li>
        <li>
          <span className="text-ink">Standard section headings.</span>{" "}
          EXPERIENCE, EDUCATION, SKILLS, PROJECTS. Clever headings (&quot;Where
          I&apos;ve been&quot;) can cost you an entire section — if a section
          extracts empty while its heading exists in your text, that&apos;s
          scored as the most serious parse failure there is.
        </li>
        <li>
          <span className="text-ink">One or two pages.</span> Engineering
          convention is 1 page under ~10 years of experience, 2 at most.
          <RuleChip rule="page-count" />
        </li>
        <li>
          <span className="text-ink">No graphics, icons, or skill bars.</span>{" "}
          Parsers can&apos;t read them; at best they&apos;re invisible, at worst
          they mangle nearby text.
          <Convention />
        </li>
        <li>
          <span className="text-ink">Name, email, and phone as plain text</span>{" "}
          — not inside a header image or text box. Missing contact essentials
          are the heaviest per-field deductions in the score.
        </li>
      </ul>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        The parser preview shows you the result directly: your CV side-by-side
        with what was extracted, mis-reads flagged. And once your findings are
        fixed, the ATS-safe export gives you a copy in a layout we&apos;ve
        verified against the same live parsing engine.
      </p>

      <Eyebrow>Write bullets that carry evidence</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        A recruiter skims bullets for outcomes. The classic frameworks all force
        the same discipline — say what happened, prove it with a number:
      </p>
      <ul className="mt-3 space-y-2 text-sm leading-relaxed text-ink-soft">
        <li>
          <span className="font-mono text-ink">XYZ</span> — accomplished X,
          measured by Y, by doing Z. &quot;Cut p95 API latency 40%, measured in
          New Relic, by adding Redis caching and tightening the worst
          queries.&quot;
        </li>
        <li>
          <span className="font-mono text-ink">STAR</span> — situation, task,
          action, result. Better for interviews than bullets, but the R is
          non-negotiable either way.
        </li>
        <li>
          <span className="font-mono text-ink">CAR</span> — challenge, action,
          result. &quot;Facing 3× traffic growth, redesigned the pipeline on
          Kafka — 2M events/day with zero downtime.&quot;
        </li>
      </ul>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        The lint checks the failure modes of that discipline:
      </p>
      <ul className="mt-3 space-y-2 text-sm leading-relaxed text-ink-soft">
        <li>
          <span className="text-ink">Weak openers.</span> &quot;Responsible
          for&quot;, &quot;worked on&quot;, &quot;helped&quot; — duty phrasing,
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
          speed, money, users, hours saved — anything countable makes the same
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
          current — mixing them reads as unedited.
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
        tightens <em>your</em> answer — suggestions are composed only from your
        own material, and any invented number is rejected automatically before
        you see it. We don&apos;t write bullets for you; a generated achievement
        is a lie with good grammar.
      </p>

      <Eyebrow>The summary (if you have one)</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        Convention says skip the summary unless you&apos;re changing careers or
        past ~10 years of experience — your bullets should carry the story. If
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
          A skills section is receipts for the bullets — a recruiter can&apos;t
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
          simple category labels parse best — we verified against the live
          engine that decorative separators and inline category labels create
          phantom terms.
          <Convention />
        </li>
        <li>
          <span className="text-ink">
            Know that parsers rewrite your skills.
          </span>{" "}
          Normalization can replace what you wrote with something else entirely
          — we&apos;ve watched &quot;Vercel&quot; become &quot;Linux
          Kernel&quot;. The preview shows every replacement in red, because a
          recruiter searching your actual term gets zero hits on the replaced
          one.
        </li>
      </ul>

      <Eyebrow>Using a chatbot instead</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        You can get useful CV feedback for free by pasting your CV into any
        capable chatbot with a good prompt — genuinely, try it. Two things it
        can&apos;t show you, because it never sees them: what an ATS{" "}
        <em>actually extracts</em> from your specific file (layout survives or
        it doesn&apos;t — that&apos;s a parser question, not a language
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
        to see all of this against your own file — nothing is stored, and the
        method behind every number is on the{" "}
        <Link
          href="/methodology"
          className="text-accent hover:text-accent-hover"
        >
          methodology page
        </Link>
        .
      </p>
    </main>
  );
}

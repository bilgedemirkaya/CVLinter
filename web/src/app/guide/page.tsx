import type { Metadata } from "next";
import Link from "next/link";
import rules from "@/data/rules.json";

export const metadata: Metadata = {
  title: "CV guide",
  description:
    "How to write an engineering CV that hiring software can read, and how Cvlinter checks each point. No keyword counting, no made-up scores.",
};

/* The one public explanation: what makes a CV work, mapped to the checks
   this tool actually runs, plus exactly how the read score is worked out.
   Every "checked" chip names a real rule, and the numbers below are the
   ones in api/app/services/score.py. Never claim a check or a number that
   doesn't exist in the code. When the scoring code changes, this page
   changes in the same release.

   Plain words only: this page is read by job seekers, not engineers of
   this codebase. Say "read", not "parse"; "problem", not "finding". */

const PROBLEM_SIZES = [
  [
    "big",
    "55%",
    "the software read something wrong (a job title in the company slot, a section it lost)",
  ],
  [
    "medium",
    "22%",
    "worth checking (missing dates, a part it was unsure about)",
  ],
  ["small", "5%", "a minor note"],
] as const;

// Mirrors MIN_ANSWERS in api/scripts/build_pay_table.py.
const MIN_PAY_ANSWERS = 30;

const SECTION_WEIGHTS = [
  ["experience", 40],
  ["skills", 25],
  ["contact", 20],
  ["education", 15],
  ["projects", 10],
] as const;

// How the rule list labels its two kinds of check.
const KIND_LABEL: Record<string, string> = {
  parse: "reading",
  content: "writing",
};

function Eyebrow({ id, children }: { id?: string; children: React.ReactNode }) {
  return (
    <h2
      id={id}
      className="mb-3 mt-12 scroll-mt-6 font-mono text-xs uppercase tracking-[0.02em] text-ink-faint"
    >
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
      common advice
    </span>
  );
}

export default function GuidePage() {
  return (
    <main className="mx-auto w-full max-w-2xl flex-1 px-6 py-16">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">
          Writing a CV that gets read
        </h1>
        <p className="mt-3 leading-relaxed text-ink-soft">
          What works in an engineering CV, and how we check each point against
          yours. A lot of this comes from the{" "}
          <a
            href="https://www.reddit.com/r/EngineeringResumes/wiki/index/"
            className="text-accent hover:text-accent-hover"
          >
            r/EngineeringResumes wiki
          </a>
          , which is worth reading in full.
        </p>
        <p className="mt-3 leading-relaxed text-ink-soft">
          One term first: an <span className="text-ink">ATS</span> (applicant
          tracking system) is the software most companies use to collect
          applications. It reads your CV into a profile that recruiters search
          and skim. If it reads something wrong, a person may never see it.
        </p>
      </header>

      <Eyebrow>How most &quot;AI resume scores&quot; work</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        Most paid resume tools do one thing: turn your CV and the job post into
        text, count the words they share, and sell that count back to you as a
        score. A &quot;95% match&quot; means your CV repeats most of the
        post&apos;s words. It says nothing about whether your experience is
        real, relevant, or easy to read. And the advice is always the same: add
        more keywords. Recruiters&apos; tools keep getting better at spotting
        exactly that.
      </p>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        We work differently, and you can check each difference:
      </p>
      <ul className="mt-3 space-y-2 text-sm leading-relaxed text-ink-soft">
        <li>
          <span className="text-ink">The score measures one thing:</span> how
          much of your CV the software reads correctly. Every lost point is
          listed, and the exact method is{" "}
          <Link href="#score" className="text-accent hover:text-accent-hover">
            explained below
          </Link>
          .
        </li>
        <li>
          <span className="text-ink">Your writing never gets a score.</span>{" "}
          Good writing is a judgment call, so you get a list instead, like
          &quot;1 thing to fix, 2 to consider&quot;, and each one points at a
          specific line. No made-up &quot;your content is 62/100&quot;.
        </li>
        <li>
          <span className="text-ink">We never write for you.</span> You edit
          your own lines. A bullet we wrote would be a claim you might not be
          able to back up in an interview.
        </li>
      </ul>

      <Eyebrow>Bullets that show what you did</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        A good bullet says what you did, what changed, and how you know. Three
        common ways to shape one:
      </p>
      <ul className="mt-3 space-y-2 text-sm leading-relaxed text-ink-soft">
        <li>
          <span className="font-mono text-ink">XYZ</span>: did X, measured by Y,
          by doing Z. &quot;Cut page load time 40%, measured in New Relic, by
          adding caching and fixing the slowest database queries.&quot;
        </li>
        <li>
          <span className="font-mono text-ink">STAR</span>: situation, task,
          action, result. Better for interviews than bullets, but the result
          matters either way.
        </li>
        <li>
          <span className="font-mono text-ink">CAR</span>: challenge, action,
          result. &quot;Traffic tripled, so redesigned the data pipeline. 2M
          events a day, no downtime.&quot;
        </li>
      </ul>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        We check for the usual ways bullets fall short:
      </p>
      <ul className="mt-3 space-y-2 text-sm leading-relaxed text-ink-soft">
        <li>
          <span className="text-ink">Weak openers.</span> &quot;Responsible
          for&quot;, &quot;worked on&quot;, &quot;helped&quot;. They describe a
          duty, not a result. Start with what you built, led, cut, or shipped.
          <RuleChip rule="weak-opener" />
        </li>
        <li>
          <span className="text-ink">A duty in disguise.</span> A bullet can
          start strong and still just describe the job. Checked one bullet at a
          time.
          <RuleChip rule="responsibility-phrasing" />
        </li>
        <li>
          <span className="text-ink">Jobs with no numbers at all.</span> Users,
          speed, money, hours saved. Anything you can count makes a claim
          believable.
          <RuleChip rule="no-metric" />
        </li>
        <li>
          <span className="text-ink">Claims with no proof.</span> &quot;Greatly
          improved performance&quot; says you did something and shows nothing.
          <RuleChip rule="vague-claim" />
        </li>
        <li>
          <span className="text-ink">Bullets too long or too short.</span> Past
          about 45 words, people stop reading. A four-word bullet uses a line
          and says nothing.
          <RuleChip rule="long-bullet" />
        </li>
        <li>
          <span className="text-ink">&quot;I&quot;, and mixed tenses.</span>{" "}
          Leave out &quot;I&quot;. Use past tense for finished work and present
          tense for your current job. Mixing them looks unedited.
          <RuleChip rule="first-person" />
        </li>
        <li>
          <span className="text-ink">Typos.</span> The first thing a careful
          reader notices. British spellings and tech words like
          &quot;frontend&quot; are fine. A typo, or an &quot;I&quot; at the
          start of a bullet, has a one-click fix in the problems view.
          <RuleChip rule="typo" />
        </li>
        <li>
          <span className="text-ink">Periods at the end of bullets.</span>{" "}
          Either way is fine. Mixing both isn&apos;t.
          <Convention />
        </li>
      </ul>

      <Eyebrow>The summary (if you have one)</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        Common advice is to skip the summary unless you&apos;re changing careers
        or have 10+ years of experience. Your bullets should tell the story. If
        you keep one, make it two or three short sentences of facts someone can
        check (years, tools, scale, industry), with no adjectives they
        can&apos;t. &quot;Passionate, results-driven team player&quot; spends
        your most-read line saying nothing.
        <RuleChip rule="summary-buzzword" />
        <RuleChip rule="summary-length" />
      </p>

      <Eyebrow>Skills that hold up</Eyebrow>
      <ul className="mt-3 space-y-2 text-sm leading-relaxed text-ink-soft">
        <li>
          <span className="text-ink">
            Show every skill you list somewhere in your work.
          </span>{" "}
          Your bullets are the proof for your skills list. A recruiter
          can&apos;t trust a skill no job or project shows.
          <RuleChip rule="skill-unevidenced" />
        </li>
        <li>
          <span className="text-ink">
            And the other way round: list the tools you actually used.
          </span>{" "}
          Recruiters often search the skills section, so a tool mentioned only
          in a sentence can be missed.
          <RuleChip rule="skill-unlisted" />
        </li>
        <li>
          <span className="text-ink">Plain lists separated by commas</span>,
          under simple labels like &quot;Languages:&quot;, are read best. We
          tested it: fancy separators and labels mixed into the list make the
          software invent skills you don&apos;t have.
          <Convention />
        </li>
        <li>
          <span className="text-ink">
            Don&apos;t change a skill&apos;s name to please one program.
          </span>{" "}
          Every ATS files skills under its own names. The one we use has filed
          &quot;LLMs&quot; as &quot;LMMS&quot; and &quot;Vercel&quot; as
          &quot;Linux Kernel&quot;. Most recruiters search the words you wrote,
          so the correct name is the right one, and we never count a renamed
          skill against you.
        </li>
      </ul>

      <Eyebrow id="score">How the read score is worked out</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        The read score measures one thing: how much of your CV an ATS reads
        correctly. It doesn&apos;t judge your experience, your writing, or your
        fit for a job. A great CV in a layout the software can&apos;t follow
        scores low, and that&apos;s the point. We send your file through the
        same kind of CV-reading software real ATSs use, then look for the places
        it likely got wrong. Each problem takes a set share of its
        section&apos;s points, so the score is just a total of the problems you
        can already see.
      </p>
      <table className="mt-4 w-full font-mono text-sm">
        <thead>
          <tr className="text-left text-xs uppercase tracking-[0.02em] text-ink-faint">
            <th className="pb-2 font-medium">problem</th>
            <th className="pb-2 font-medium">takes</th>
            <th className="pb-2 font-medium">meaning</th>
          </tr>
        </thead>
        <tbody>
          {PROBLEM_SIZES.map(([size, damage, meaning]) => (
            <tr key={size} className="border-t border-line">
              <td className="py-2 pr-4 align-top">{size}</td>
              <td className="py-2 pr-4 align-top tabular-nums">−{damage}</td>
              <td className="py-2 font-sans text-ink-soft">{meaning}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <ul className="mt-4 space-y-2 text-sm leading-relaxed text-ink-soft">
        <li>
          <span className="text-ink">One item out of many hurts less.</span> A
          problem with one of your five jobs costs less than a problem with all
          five, so fixing four of them visibly raises the score. We count at
          most 10 items per section, so a long section can&apos;t hide a real
          problem.
        </li>
        <li>
          <span className="text-ink">
            Each problem takes a share of what&apos;s left.
          </span>{" "}
          Two problems don&apos;t simply add up; the second takes its share of
          the points the first one left. A section with many problems drops
          toward zero without hitting it, so the score can still tell bad from
          worse. (The exact formula: section score ={" "}
          <span className="font-mono">100 × (1 − share₁) × (1 − share₂) …</span>
          )
        </li>
        <li>
          <span className="text-ink">Missing sections.</span> If your CV has a
          section heading but the software read nothing under it, that&apos;s
          the worst problem we can find, and the section loses 95% of its
          points. If your CV simply doesn&apos;t have that section, it
          isn&apos;t scored at all and you get a note instead. The same goes for
          projects: a projects heading with nothing read under it counts against
          you, and no projects heading at all doesn&apos;t.
        </li>
        <li>
          <span className="text-ink">Only the skills you wrote.</span> Whether
          you have a skills section depends on the section you wrote, not on
          skills the software guessed from your sentences. A CV with no skills
          section gets no skills score, instead of a score for a list you never
          wrote. Once you have one, it only loses points if the software
          can&apos;t read it.
        </li>
        <li>
          <span className="text-ink">No letter grades.</span> Just numbers out
          of 100, for the whole CV and each section. Letters would be a second
          scale to learn that adds nothing.
        </li>
      </ul>
      <p className="mt-4 text-sm leading-relaxed text-ink-soft">
        How much each section counts, out of the sections your CV has:{" "}
        {SECTION_WEIGHTS.map(([section, weight], i) => (
          <span key={section}>
            {i > 0 ? ", " : ""}
            <span className="font-mono text-ink">{section}</span> {weight}
          </span>
        ))}
        . Experience counts most because it&apos;s what recruiters search.
        Contact matters because a misread email means no reply at all. The
        problem sizes are our best judgment, not yet based on data, and
        we&apos;re checking them against real CVs. Every score shows which
        version of this method made it, and when the method changes, the version
        and this page change together.
      </p>

      <Eyebrow>What we never do</Eyebrow>
      <ul className="space-y-2 text-sm leading-relaxed text-ink-soft">
        <li>
          <span className="text-ink">No grade for your writing.</span> Writing
          problems are listed one by one. They never add up to a &quot;your CV
          is X/100&quot;, and they never change the read score.
        </li>
        <li>
          <span className="text-ink">No keyword advice.</span> Nothing here
          tells you to add a word to get past a filter. Job match shows what a
          post asks for that your CV doesn&apos;t cover, and leaves the fix to
          you.
        </li>
        <li>
          <span className="text-ink">No writing in your name.</span> You edit
          your own lines, and nothing changes in your CV unless you change it.
        </li>
        <li>
          <span className="text-ink">No made-up sections.</span> The clean PDF
          you can download contains what we read from your CV plus your own
          edits, in one simple layout. Your skills section is copied from your
          CV&apos;s own text, and if your CV had none, the PDF has none. It
          keeps your CV&apos;s page count and never drops anything to get there.
        </li>
        <li>
          <span className="text-ink">No storage.</span> Your CV is read in
          memory, then thrown away, and never used to train anything. We only
          log counts, like which checks went off, never what your CV says. The{" "}
          <Link href="/privacy" className="text-accent hover:text-accent-hover">
            privacy page
          </Link>{" "}
          lists every service that touches your file.
        </li>
      </ul>

      <Eyebrow id="job-match">How job match works</Eyebrow>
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
        An AI reads the post and sorts the items, and then our code checks every
        answer against your CV. A match needs a real line behind it, or it moves
        down a group. It never suggests words to add: if something is missing,
        the honest fix is experience, not a keyword.
      </p>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        For everything you don&apos;t fully have, you get a next step: something
        to go and do, like a small side project, using it at work, or a course.
        The top three gaps the job requires are listed first. It&apos;s advice
        on what to do, never on what to write.
      </p>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        <span className="text-ink">Ready to apply, 0 to 10.</span> A rough
        estimate worked out from the table, not by the AI. Each thing the job
        requires counts twice as much as a nice to have. You get full credit for
        &quot;You have it&quot;, 60% for a close match, 40% for listed, not
        shown, and nothing for not in your CV. 7 or more reads as apply, 4 to 6
        as a stretch, and 3 or less as a mismatch. It can&apos;t see the
        company, the team or the person reading your CV, so treat it as a hint.
      </p>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        <span className="text-ink">Pay for the job.</span> If the post states a
        pay range, we show it, but only numbers that appear in the post itself.
        If it doesn&apos;t, we show what developers typically earn in the
        job&apos;s city for the years it asks for (or that its title implies),
        from the same survey as your own range. If the post doesn&apos;t say
        where the job is, we show nothing.
      </p>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        <span className="text-ink">Tailoring your CV for the job.</span> Three
        kinds of change, none of which adds a word: move the line the job cares
        about most to the top of its job, cut a bullet nothing in the post
        points at from a long job, or open a line where you may have used
        something the job asks for, so you can say so yourself.
      </p>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        <span className="text-ink">Calculate again.</span> After you edit your
        CV, check the same job post again. The match reads your CV as you edited
        it, and shows your old score next to the new one.
      </p>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        <span className="text-ink">Reach out.</span> If the post names someone,
        like the hiring manager, we link to a LinkedIn search for them, plus any
        email address the post gives. We only show names written in the post,
        and we never write the message for you.
      </p>

      <Eyebrow id="pay">How the pay range works</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        &quot;What you could ask for next&quot; is a rough guess for fun and
        motivation, not an offer. It works in three steps:
      </p>
      <ol className="mt-3 list-decimal space-y-2 pl-5 text-sm leading-relaxed text-ink-soft">
        <li>
          <span className="text-ink">A starting point.</span> If you type your
          current pay, that&apos;s it. If not, we use what developers in your
          country with your years of experience earn: the middle half of the
          answers in the{" "}
          <a
            href="https://survey.stackoverflow.co/"
            className="text-accent hover:text-accent-hover"
          >
            Stack Overflow Developer Survey
          </a>{" "}
          for 2025 and 2026, in your own currency. We only show a range when at
          least {MIN_PAY_ANSWERS} people answered.
        </li>
        <li>
          <span className="text-ink">Big cities.</span> Pay in places like
          London, Berlin or New York runs higher, so a big city adds 10% to the
          low end and 15% to the high end.
        </li>
        <li>
          <span className="text-ink">Changing jobs.</span> A new job usually
          comes with a raise, so we add 10% to the low end and 40% to the high
          end. That&apos;s our rule of thumb, not survey data.
        </li>
      </ol>
      <p className="mt-3 text-sm leading-relaxed text-ink-soft">
        Your years and country come from your CV, and you can change both. It
        knows nothing about your company, your skills or how well you negotiate,
        and those matter more than any table. Editing your CV doesn&apos;t move
        the number. Everything runs in your browser, so pay you type never
        reaches us. The survey data is published under the Open Database
        License.
      </p>

      <Eyebrow id="rules">Every check, in the order to fix them</Eyebrow>
      <p className="text-sm leading-relaxed text-ink-soft">
        All {rules.length} of them, taken straight from the list the report
        uses, so this page always matches what we check. The order is the order
        to fix things in: something the software read wrong comes before a
        bullet that&apos;s a little long.{" "}
        <span className="font-mono text-ink">{KIND_LABEL.parse}</span> means the
        software couldn&apos;t read something correctly, and it lowers the
        score. <span className="font-mono text-ink">{KIND_LABEL.content}</span>{" "}
        means it reads fine but could say more, and it never touches the score.
      </p>
      <ol className="mt-4 space-y-4">
        {rules.map((rule) => (
          <li key={rule.id} className="border-t border-line pt-3">
            <div className="flex flex-wrap items-baseline gap-x-2">
              <span className="w-16 shrink-0 font-mono text-xs text-ink-faint">
                {KIND_LABEL[rule.lane] ?? rule.lane}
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
        You can get useful CV feedback for free by pasting your CV into a good
        chatbot. Try it. Two things it can&apos;t show you, because it never
        sees them: what an ATS <em>actually reads</em> from your file (that
        depends on your layout, not your words), and whether its rewrite drifted
        from what you can back up in an interview. The second one matters:
        generic AI rewrites are exactly what recruiters&apos; tools are learning
        to spot. Everything here checks your real file with real CV-reading
        software, and never puts words in your mouth.
      </p>

      <p className="mt-12 text-sm leading-relaxed text-ink-soft">
        <Link href="/" className="text-accent hover:text-accent-hover">
          Check your CV
        </Link>{" "}
        to see all of this on your own file. Nothing is stored. If a check gets
        something wrong, or the software misreads part of your CV,{" "}
        <Link href="/contact" className="text-accent hover:text-accent-hover">
          tell us
        </Link>
        . That&apos;s how the checks get better.
      </p>
    </main>
  );
}

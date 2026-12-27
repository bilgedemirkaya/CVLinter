"use client";

import { useState } from "react";
import {
  ApiError,
  matchJob,
  type ApprovedFix,
  type BulletOrder,
  type JobMatch,
  type MatchStatus,
  type MatchedAsk,
  type JobFacts,
  type ParseResponse,
  type PostedPay,
  type Readiness,
  type TailorStep,
} from "@/lib/api";
import { countryInSentence, formatPay, rolePay } from "@/lib/pay";
import type { LineRef } from "./ExportPreview";

/* Paste a job post, get a table: each thing the post asks for, which of four
   groups it falls in, and the lines of the CV that back that up. The groups
   are decided by the server and checked against the cited lines, so a row
   never claims more than the CV shows. */

const GROUPS: Record<MatchStatus, { label: string; tone: string }> = {
  have: {
    label: "You have it",
    tone: "border-good/40 bg-good/10 text-good",
  },
  close: {
    label: "Close match",
    tone: "border-info/40 bg-info/10 text-info",
  },
  listed: {
    label: "Listed, not shown",
    tone: "border-warn/40 bg-warn/10 text-warn",
  },
  missing: {
    label: "Not in your CV",
    tone: "border-error/40 bg-error/10 text-error",
  },
};

function Proof({ row }: { row: MatchedAsk }) {
  return (
    <div className="space-y-2">
      {row.status === "close" && row.similar && (
        <p className="text-ink">
          You used <span className="font-medium">{row.similar}</span>.
        </p>
      )}
      {row.lines.map((line) => (
        <p key={line.index} className="text-ink-soft">
          &ldquo;{line.text}&rdquo;{" "}
          <span className="font-mono text-xs text-ink-faint">{line.where}</span>
        </p>
      ))}
      {row.lines.length === 0 && <p className="text-ink-soft">{row.note}</p>}
      {row.next_step && (
        <p className="text-ink-soft">
          <span className="mr-1.5 font-mono text-xs text-accent">
            next step
          </span>
          {row.next_step}
        </p>
      )}
    </div>
  );
}

// The biggest gaps first: a must-have they lack beats one they're close to.
const FOCUS_ORDER: MatchStatus[] = ["missing", "close", "listed"];
const FOCUS_COUNT = 3;

function WhereToFocus({ match }: { match: JobMatch }) {
  const focus = match.asks
    .filter((row) => row.required && row.next_step)
    .sort(
      (a, b) => FOCUS_ORDER.indexOf(a.status) - FOCUS_ORDER.indexOf(b.status),
    )
    .slice(0, FOCUS_COUNT);
  if (focus.length === 0) {
    return (
      <p className="mt-4 text-sm text-ink-soft">
        You have everything it requires. Go apply.
      </p>
    );
  }
  return (
    <div className="mt-5 rounded-md border border-line bg-base px-4 py-3">
      <p className="text-sm font-medium text-ink">What to work on</p>
      <ol className="mt-2 list-decimal space-y-1.5 pl-5 text-sm leading-relaxed text-ink-soft">
        {focus.map((row) => (
          <li key={row.ask}>
            <span className="text-ink">{row.ask}:</span> {row.next_step}
          </li>
        ))}
      </ol>
    </div>
  );
}

const READINESS: Record<
  Readiness["label"],
  { label: string; meaning: string; bar: string; text: string }
> = {
  apply: {
    label: "Apply",
    meaning: "You fit most of it.",
    bar: "bg-good",
    text: "text-good",
  },
  stretch: {
    label: "Stretch",
    meaning: "You fit some of it.",
    bar: "bg-warn",
    text: "text-warn",
  },
  mismatch: {
    label: "Mismatch",
    meaning: "You fit little of it so far.",
    bar: "bg-error",
    text: "text-error",
  },
};

// Ten cells filled up to the score: a thermometer, not a grade.
function ReadinessBar({
  readiness,
  previous,
}: {
  readiness: Readiness;
  previous: number | null; // the score before the last re-check
}) {
  const look = READINESS[readiness.label];
  return (
    <div>
      <div className="flex items-baseline gap-3">
        <span className={`text-2xl font-semibold tabular-nums ${look.text}`}>
          {readiness.score}
          <span className="text-base font-normal text-ink-faint">/10</span>
        </span>
        <span className={`font-mono text-sm font-medium ${look.text}`}>
          {look.label}
        </span>
        {previous !== null && previous !== readiness.score && (
          <span className="font-mono text-xs text-ink-faint">
            was {previous}/10
          </span>
        )}
      </div>
      <div
        className="mt-2 flex gap-1"
        role="img"
        aria-label={`Ready to apply: ${readiness.score} out of 10`}
      >
        {Array.from({ length: 10 }, (_, i) => (
          <span
            key={i}
            className={`h-2 flex-1 rounded-sm ${i < readiness.score ? look.bar : "bg-line"}`}
          />
        ))}
      </div>
      <p className="mt-2 text-sm text-ink">
        {look.meaning}{" "}
        <span className="text-xs text-ink-faint">
          An estimate.{" "}
          <a
            href="/guide#job-match"
            className="text-accent hover:text-accent-hover"
          >
            How
          </a>
        </span>
      </p>
    </div>
  );
}

const PERIOD: Record<PostedPay["period"], string> = {
  year: "a year",
  month: "a month",
  day: "a day",
  hour: "an hour",
};

function money(amount: number, currency: string): string {
  try {
    return formatPay(amount, currency);
  } catch {
    // a currency code Intl doesn't know: show the number plainly
    return `${amount.toLocaleString("en")} ${currency}`;
  }
}

function PostedPayLine({ pay, job }: { pay: PostedPay | null; job: JobFacts }) {
  if (!pay) {
    const typical =
      job.country_code && job.years !== null
        ? rolePay(job.country_code, job.years, job.city)
        : null;
    if (!typical) {
      return <p className="text-sm text-ink-soft">No pay listed.</p>;
    }
    const [low, high] = typical.range;
    return (
      <p className="text-sm text-ink-soft">
        No pay listed. Typical in{" "}
        {job.city ?? countryInSentence(job.country_code!)}:{" "}
        <span className="text-ink">
          {money(low, typical.currency)} to {money(high, typical.currency)}
        </span>{" "}
        a year{" "}
        <a
          href="/guide#pay"
          className="text-xs text-accent hover:text-accent-hover"
        >
          (estimate)
        </a>
      </p>
    );
  }
  const range =
    pay.low === pay.high
      ? money(pay.low, pay.currency)
      : `${money(pay.low, pay.currency)} to ${money(pay.high, pay.currency)}`;
  return (
    <p className="text-sm text-ink-soft">
      Pay: <span className="text-ink">{range}</span> {PERIOD[pay.period]}
    </p>
  );
}

function sameOrder(a: string[] | undefined, b: string[]): boolean {
  return !!a && a.length === b.length && a.every((text, i) => text === b[i]);
}

function clip(text: string, max = 110): string {
  return text.length > max ? `${text.slice(0, max).trimEnd()}…` : text;
}

const stepButton =
  "shrink-0 rounded-md border border-accent px-3 py-1 font-mono text-xs font-medium text-accent transition-colors duration-120 ease-out hover:bg-accent/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent";
const undoButton =
  "shrink-0 font-mono text-xs text-ink-faint transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent";

/* Changes that aim the CV at this job using only its own lines: move the
   bullets the job cares about up, cut one it doesn't, or open a line the
   user might add something to. Nothing here writes words. */
function Tailoring({
  steps,
  fixes,
  bulletOrder,
  onReorderBullets,
  onEdit,
  onRevert,
  onFocusLine,
}: {
  steps: TailorStep[];
  fixes: ApprovedFix[];
  bulletOrder: BulletOrder;
  onReorderBullets: (where: string, order: string[] | null) => void;
  onEdit: (fix: ApprovedFix) => void;
  onRevert: (fix: ApprovedFix) => void;
  onFocusLine: (line: LineRef) => void;
}) {
  if (steps.length === 0) return null;
  return (
    <div className="mt-6">
      <p className="text-sm font-medium text-ink">Tailor your CV</p>
      <ul className="mt-3 divide-y divide-line rounded-md border border-line bg-base">
        {steps.map((step) => {
          const key = `${step.kind}|${step.where}|${step.title}|${step.source ?? ""}`;
          return (
            <li
              key={key}
              title={step.reason}
              className="flex items-start justify-between gap-4 px-4 py-3"
            >
              <div className="min-w-0 text-sm">
                <p className="text-ink">{step.title}</p>
                {step.source && (
                  <p className="mt-1 text-ink-soft">
                    &ldquo;{clip(step.source)}&rdquo;
                  </p>
                )}
              </div>
              <StepAction
                step={step}
                fixes={fixes}
                bulletOrder={bulletOrder}
                onReorderBullets={onReorderBullets}
                onEdit={onEdit}
                onRevert={onRevert}
                onFocusLine={onFocusLine}
              />
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function StepAction({
  step,
  fixes,
  bulletOrder,
  onReorderBullets,
  onEdit,
  onRevert,
  onFocusLine,
}: {
  step: TailorStep;
  fixes: ApprovedFix[];
  bulletOrder: BulletOrder;
  onReorderBullets: (where: string, order: string[] | null) => void;
  onEdit: (fix: ApprovedFix) => void;
  onRevert: (fix: ApprovedFix) => void;
  onFocusLine: (line: LineRef) => void;
}) {
  if (step.kind === "move-up") {
    if (sameOrder(bulletOrder[step.where], step.order)) {
      return (
        <button
          type="button"
          className={undoButton}
          onClick={() => onReorderBullets(step.where, null)}
        >
          moved · undo
        </button>
      );
    }
    return (
      <button
        type="button"
        className={stepButton}
        onClick={() => onReorderBullets(step.where, step.order)}
      >
        move
      </button>
    );
  }
  const source = step.source;
  if (!source) return null;
  if (step.kind === "cut") {
    const cut = fixes.find(
      (f) => f.original === source && f.where === step.where && !f.revised,
    );
    if (cut) {
      return (
        <button
          type="button"
          className={undoButton}
          onClick={() => onRevert(cut)}
        >
          cut · undo
        </button>
      );
    }
    return (
      <button
        type="button"
        className={stepButton}
        onClick={() =>
          onEdit({
            where: step.where,
            rule: "deleted",
            original: source,
            revised: "",
          })
        }
      >
        cut
      </button>
    );
  }
  return (
    <button
      type="button"
      className={stepButton}
      onClick={() => onFocusLine({ where: step.where, source })}
    >
      edit
    </button>
  );
}

function linkedInSearch(words: string): string {
  return `https://www.linkedin.com/search/results/people/?keywords=${encodeURIComponent(words)}`;
}

/* People the post names, and its contact emails. A short note to the
   hiring manager can get an application read; we link to a LinkedIn
   search rather than guess at a profile. */
function PeopleToContact({ job }: { job: JobFacts }) {
  if (job.contacts.length === 0 && job.emails.length === 0 && !job.company) {
    return null;
  }
  const link = "text-accent hover:text-accent-hover";
  return (
    <div className="mt-6">
      <p className="text-sm font-medium text-ink">Reach out</p>
      <ul className="mt-2 space-y-1.5 text-sm text-ink-soft">
        {job.contacts.map((person) => (
          <li key={person.name}>
            <span className="text-ink">{person.name}</span>
            {person.role && `, ${person.role}`}:{" "}
            <a
              href={linkedInSearch(
                [person.name, job.company].filter(Boolean).join(" "),
              )}
              target="_blank"
              rel="noopener noreferrer"
              className={link}
            >
              find on LinkedIn
            </a>
          </li>
        ))}
        {job.emails.map((email) => (
          <li key={email}>
            Email:{" "}
            <a href={`mailto:${email}`} className={link}>
              {email}
            </a>
          </li>
        ))}
        {job.contacts.length === 0 && job.company && (
          <li>
            <a
              href={linkedInSearch(`${job.company} recruiter`)}
              target="_blank"
              rel="noopener noreferrer"
              className={link}
            >
              Find recruiters at {job.company} on LinkedIn
            </a>
          </li>
        )}
      </ul>
    </div>
  );
}

function Summary({ match }: { match: JobMatch }) {
  const total = match.asks.length;
  const close = match.close > 0 ? `, plus ${match.close} close` : "";
  return (
    <p className="text-sm text-ink">
      You have {match.have} of {total} things it asks for{close}.
    </p>
  );
}

export function JobMatchPanel({
  result,
  fixes,
  bulletOrder,
  exporting,
  onReorderBullets,
  onEdit,
  onRevert,
  onFocusLine,
  onDownload,
}: {
  result: ParseResponse;
  fixes: ApprovedFix[];
  bulletOrder: BulletOrder;
  exporting: boolean;
  onReorderBullets: (where: string, order: string[] | null) => void;
  onEdit: (fix: ApprovedFix) => void;
  onRevert: (fix: ApprovedFix) => void;
  onFocusLine: (line: LineRef) => void;
  onDownload: () => void;
}) {
  const [jdText, setJdText] = useState("");
  const [match, setMatch] = useState<JobMatch | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // the edits the current match was made with, to know when it's out of
  // date, and the score before the last re-check
  const [matchedFixes, setMatchedFixes] = useState("");
  const [previous, setPrevious] = useState<number | null>(null);
  const fixesKey = JSON.stringify(fixes);

  async function compare() {
    setLoading(true);
    setError(null);
    try {
      const next = await matchJob(result, jdText, fixes);
      setPrevious(match ? match.readiness.score : null);
      setMatch(next);
      setMatchedFixes(fixesKey);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "The match didn't finish. Try again.",
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="rounded-lg border border-line bg-surface p-6">
      {!match && (
        <p className="mb-4 text-sm text-ink-soft">
          Paste a job post to see how you fit.
        </p>
      )}

      {!match && (
        <>
          <label htmlFor="job-post" className="sr-only">
            Job post
          </label>
          <textarea
            id="job-post"
            value={jdText}
            onChange={(e) => setJdText(e.target.value)}
            rows={8}
            placeholder="Paste the job post"
            className="w-full rounded-md border border-line bg-base px-3 py-2 text-sm text-ink placeholder:text-ink-faint focus:border-accent focus:outline-none"
          />
          <div className="mt-3 flex items-center gap-4">
            <button
              type="button"
              onClick={compare}
              disabled={loading || jdText.trim().length === 0}
              className="rounded-md border border-accent px-4 py-2 font-mono text-sm font-medium text-accent transition-colors duration-120 ease-out hover:bg-accent/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:pointer-events-none disabled:opacity-50"
            >
              {loading ? "comparing…" : "compare"}
            </button>
            {loading && (
              <span className="text-sm text-ink-soft">About 20 seconds.</span>
            )}
          </div>
        </>
      )}

      {error && <p className="mt-3 text-sm text-error">{error}</p>}

      {match && (
        <>
          {fixesKey !== matchedFixes && (
            <div className="mb-5 flex flex-wrap items-center gap-3 rounded-md border border-accent/40 bg-accent/5 px-4 py-2.5 text-sm text-ink">
              <span>Your CV changed.</span>
              <button
                type="button"
                onClick={compare}
                disabled={loading}
                className={stepButton}
              >
                {loading ? "calculating…" : "calculate again with my changes"}
              </button>
            </div>
          )}
          <ReadinessBar readiness={match.readiness} previous={previous} />
          <div className="mt-5 space-y-1">
            <Summary match={match} />
            <PostedPayLine pay={match.posted_pay} job={match.job} />
          </div>
          <Tailoring
            steps={match.tailoring}
            fixes={fixes}
            bulletOrder={bulletOrder}
            onReorderBullets={onReorderBullets}
            onEdit={onEdit}
            onRevert={onRevert}
            onFocusLine={onFocusLine}
          />
          <WhereToFocus match={match} />
          <PeopleToContact job={match.job} />

          <table className="mt-6 w-full table-fixed border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-line font-mono text-xs tracking-[0.02em] text-ink-faint">
                <th className="w-[30%] py-2 pr-4 font-normal">They ask for</th>
                <th className="w-[20%] py-2 pr-4 font-normal">Your CV</th>
                <th className="py-2 font-normal">Where it shows</th>
              </tr>
            </thead>
            <tbody>
              {match.asks.map((row) => (
                <tr key={row.ask} className="border-b border-line align-top">
                  <td className="py-3 pr-4 text-ink">
                    {row.ask}
                    {!row.required && (
                      <span className="mt-1 block font-mono text-xs text-ink-faint">
                        nice to have
                      </span>
                    )}
                  </td>
                  <td className="py-3 pr-4">
                    <span
                      className={`inline-block rounded border px-1.5 py-0.5 font-mono text-xs ${GROUPS[row.status].tone}`}
                    >
                      {GROUPS[row.status].label}
                    </span>
                  </td>
                  <td className="py-3">
                    <Proof row={row} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          <div className="mt-6 flex flex-wrap items-center gap-4">
            <button
              type="button"
              onClick={onDownload}
              disabled={exporting}
              className="rounded-md border border-accent px-4 py-2 font-mono text-sm font-medium text-accent transition-colors duration-120 ease-out hover:bg-accent/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:pointer-events-none disabled:opacity-50"
            >
              {exporting ? "making PDF…" : "download your CV for this job"}
            </button>
            <button
              type="button"
              onClick={() => {
                setMatch(null);
                setPrevious(null);
              }}
              className="font-mono text-xs tracking-[0.02em] text-accent transition-colors duration-120 ease-out hover:text-accent-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              try another job post
            </button>
          </div>
        </>
      )}
    </section>
  );
}

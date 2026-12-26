"use client";

import { useState } from "react";
import {
  ApiError,
  matchJob,
  type JobMatch,
  type MatchStatus,
  type MatchedAsk,
  type ParseResponse,
} from "@/lib/api";

/* Paste a job post, get a table: each thing the post asks for, which of four
   groups it falls in, and the lines of the CV that back that up. The groups
   are decided by the server and checked against the cited lines, so a row
   never claims more than the CV shows. */

const GROUPS: Record<
  MatchStatus,
  { label: string; meaning: string; tone: string }
> = {
  have: {
    label: "You have it",
    meaning: "A line from your work shows it.",
    tone: "border-good/40 bg-good/10 text-good",
  },
  close: {
    label: "Close match",
    meaning: "You've used something similar.",
    tone: "border-info/40 bg-info/10 text-info",
  },
  listed: {
    label: "Listed, not shown",
    meaning: "It's in your skills or summary, but no work line shows it.",
    tone: "border-warn/40 bg-warn/10 text-warn",
  },
  missing: {
    label: "Not in your CV",
    meaning: "Nothing in your CV mentions it.",
    tone: "border-error/40 bg-error/10 text-error",
  },
};

const ORDER: MatchStatus[] = ["have", "close", "listed", "missing"];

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
        Your CV covers everything this job requires. Go apply.
      </p>
    );
  }
  return (
    <div className="mt-5 rounded-md border border-line bg-base px-4 py-3">
      <p className="text-sm font-medium text-ink">
        To become a stronger candidate for this role
      </p>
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

function Summary({ match }: { match: JobMatch }) {
  const total = match.asks.length;
  const parts = [
    `You have ${match.have} of the ${total} things this job asks for.`,
    match.close > 0 &&
      `${match.close} more ${match.close === 1 ? "is a close match" : "are close matches"}.`,
  ].filter(Boolean);
  return <p className="text-base text-ink">{parts.join(" ")}</p>;
}

export function JobMatchPanel({
  result,
  onClose,
}: {
  result: ParseResponse;
  onClose: () => void;
}) {
  const [jdText, setJdText] = useState("");
  const [match, setMatch] = useState<JobMatch | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function compare() {
    setLoading(true);
    setError(null);
    try {
      setMatch(await matchJob(result, jdText));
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
    <section className="mb-10 rounded-lg border border-line bg-surface p-6">
      <div className="mb-4 flex items-start justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-ink">Job match</h2>
          <p className="mt-1 text-sm text-ink-soft">
            Paste a job post. We list what it asks for and show where your CV
            covers it.
          </p>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="font-mono text-xs tracking-[0.02em] text-ink-faint transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          close
        </button>
      </div>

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
            placeholder="Paste the whole job post here"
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
              <span className="text-sm text-ink-soft">
                Reading the post. Usually under 20 seconds.
              </span>
            )}
          </div>
        </>
      )}

      {error && <p className="mt-3 text-sm text-error">{error}</p>}

      {match && (
        <>
          <Summary match={match} />
          <WhereToFocus match={match} />

          <ul className="mt-4 grid gap-x-6 gap-y-1 text-sm sm:grid-cols-2">
            {ORDER.map((status) => (
              <li key={status} className="text-ink-soft">
                <span
                  className={`mr-2 inline-block rounded border px-1.5 py-0.5 font-mono text-xs ${GROUPS[status].tone}`}
                >
                  {GROUPS[status].label}
                </span>
                {GROUPS[status].meaning}
              </li>
            ))}
          </ul>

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

          <button
            type="button"
            onClick={() => setMatch(null)}
            className="mt-4 font-mono text-xs tracking-[0.02em] text-accent transition-colors duration-120 ease-out hover:text-accent-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            try another job post
          </button>
        </>
      )}
    </section>
  );
}

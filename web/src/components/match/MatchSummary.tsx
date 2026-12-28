"use client";

import Link from "next/link";
import { useState } from "react";
import type { JobMatch } from "@/lib/api";
import { inlineAction } from "@/components/ui/styles";

/* How much of the post the CV shows, as a count first. The 0-10 sits behind
   "details" with its sum spelled out: both come from groups the model
   sorts, so the number is a roll-up of the list below, never a verdict. */
export function MatchSummary({
  match,
  previous,
}: {
  match: JobMatch;
  previous: JobMatch | null; // the match before the last re-check
}) {
  const [open, setOpen] = useState(false);
  const close = match.close > 0 ? `, plus ${match.close} close` : "";
  const score = match.readiness.score;
  const was = previous && previous.have !== match.have ? previous.have : null;

  return (
    <div>
      <p className="text-lg text-ink">
        You have{" "}
        <span className="font-semibold tabular-nums">
          {match.have} of {match.asks.length}
        </span>{" "}
        things it asks for{close}.
        {was !== null && (
          <span className="ml-2 font-mono text-xs text-ink-faint">
            was {was}
          </span>
        )}
      </p>
      <p className="mt-1 text-sm text-ink-soft">
        An estimate.{" "}
        <button
          type="button"
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
          className={inlineAction}
        >
          {open ? "hide" : "details"}
        </button>
      </p>

      {open && (
        <div className="mt-3 max-w-sm">
          <p className="font-mono text-sm text-ink">
            {score}/10
            {previous && previous.readiness.score !== score && (
              <span className="ml-2 text-xs text-ink-faint">
                was {previous.readiness.score}/10
              </span>
            )}
          </p>
          <div
            className="mt-1.5 flex gap-1"
            role="img"
            aria-label={`${score} out of 10`}
          >
            {Array.from({ length: 10 }, (_, i) => (
              <span
                key={i}
                className={`h-1.5 flex-1 rounded-sm ${i < score ? "bg-accent" : "bg-line"}`}
              />
            ))}
          </div>
          <p className="mt-2 text-xs leading-relaxed text-ink-faint">
            Each ask earns 1 if you have it, 0.6 if close, 0.4 if only listed.
            Must-haves count double.{" "}
            <Link href="/guide#job-match" className={inlineAction}>
              how
            </Link>
          </p>
        </div>
      )}
    </div>
  );
}

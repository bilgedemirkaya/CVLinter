"use client";

import { useState } from "react";
import {
  ApiError,
  matchJD,
  type JDMatchResult,
  type MatchedRequirement,
  type ParseResponse,
} from "@/lib/api";
import { Eyebrow } from "@/components/Eyebrow";

/* JD matching (Phase 3): paste a job description, get an honest gap
   analysis. The one place a content-adjacent number is legitimate —
   "you evidence 6 of 10 requirements" — because it's anchored to a
   concrete JD. Every claim shows its receipt. */

type State =
  | { status: "idle" }
  | { status: "matching" }
  | { status: "error"; message: string }
  | { status: "done"; result: JDMatchResult };

const STATUS_META: Record<
  MatchedRequirement["status"],
  { dot: string; label: string }
> = {
  evidenced: { dot: "bg-good", label: "evidenced" },
  mentioned: { dot: "bg-warn", label: "mentioned only" },
  missing: { dot: "bg-error", label: "missing" },
};

function RequirementRow({ row }: { row: MatchedRequirement }) {
  const meta = STATUS_META[row.status];
  const bullets = row.evidence.filter((e) => e.kind === "bullet");
  const claims = row.evidence.filter((e) => e.kind !== "bullet");

  return (
    <li className="border-t border-line py-3 first:border-t-0">
      <div className="flex items-start gap-2">
        <span
          className={`mt-[6px] h-2 w-2 shrink-0 rounded-full ${meta.dot}`}
        />
        <div className="min-w-0">
          <p className="text-sm text-ink">
            {row.requirement}{" "}
            <span className="font-mono text-xs tracking-[0.02em] text-ink-faint">
              {meta.label}
            </span>
          </p>
          {row.status === "mentioned" && (
            <p className="mt-0.5 text-xs leading-relaxed text-ink-faint">
              Listed in your {claims.map((e) => e.where).join(", ") || "skills"}
              , but no bullet shows you doing it — a recruiter can&apos;t verify
              it.
            </p>
          )}
          {row.status === "missing" && row.note && (
            <p className="mt-0.5 text-xs leading-relaxed text-ink-faint">
              {row.note}
            </p>
          )}
          {bullets.map((e) => (
            <p
              key={e.index}
              className="mt-1.5 border-l-2 border-line pl-3 text-xs leading-relaxed text-ink-soft"
            >
              {e.text}
              <span className="ml-1.5 font-mono text-ink-faint">
                — {e.where}
              </span>
            </p>
          ))}
        </div>
      </div>
    </li>
  );
}

export function JDMatchPanel({ cv }: { cv: ParseResponse }) {
  const [jdText, setJdText] = useState("");
  const [state, setState] = useState<State>({ status: "idle" });

  async function handleMatch() {
    setState({ status: "matching" });
    try {
      const result = await matchJD(jdText, cv);
      setState({ status: "done", result });
    } catch (err) {
      setState({
        status: "error",
        message:
          err instanceof ApiError
            ? err.message
            : "The matcher isn't reachable — try again in a moment.",
      });
    }
  }

  const matching = state.status === "matching";

  return (
    <section className="mt-8 rounded-lg border border-line bg-surface p-6">
      <Eyebrow>Match against a job description</Eyebrow>

      {state.status !== "done" && (
        <>
          <p className="mb-3 text-sm leading-relaxed text-ink-soft">
            Paste a job posting to see which requirements your CV{" "}
            <span className="text-ink">evidences</span> with real work, which it
            merely <span className="text-ink">mentions</span>, and which are
            honestly missing. No keyword-stuffing advice.
          </p>
          <textarea
            value={jdText}
            onChange={(e) => setJdText(e.target.value)}
            rows={6}
            placeholder="Paste the job description here…"
            aria-label="Job description"
            className="w-full rounded-md border border-line bg-elevated p-3 text-sm leading-relaxed text-ink placeholder:text-ink-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          />
          <div className="mt-3 flex items-center gap-4">
            <button
              onClick={handleMatch}
              disabled={matching || jdText.trim().length < 100}
              className="rounded-md border border-line-strong px-4 py-2 font-mono text-sm font-medium text-ink transition-colors duration-120 ease-out hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base disabled:pointer-events-none disabled:opacity-50"
            >
              {matching ? "matching…" : "match my CV"}
            </button>
            {matching && (
              <span className="flex items-center gap-2 text-sm text-ink-soft">
                <span className="pulse-soft h-2 w-2 rounded-full bg-accent" />
                Reading the posting against your bullets — a few seconds.
              </span>
            )}
            {jdText.trim().length > 0 && jdText.trim().length < 100 && (
              <span className="font-mono text-xs text-ink-faint">
                paste the full posting
              </span>
            )}
          </div>
          {state.status === "error" && (
            <p className="mt-3 rounded-md border border-error/40 bg-error/8 px-4 py-3 text-sm text-ink">
              {state.message}
            </p>
          )}
        </>
      )}

      {state.status === "done" && (
        <>
          <p className="font-mono text-sm text-ink">
            You evidence{" "}
            <span className="tabular-nums">{state.result.evidenced}</span> of{" "}
            <span className="tabular-nums">
              {state.result.requirements.length}
            </span>{" "}
            requirements
            {state.result.mentioned > 0 && (
              <span className="text-ink-soft">
                {" "}
                — {state.result.mentioned} more{" "}
                {state.result.mentioned === 1 ? "is" : "are"} mentioned but
                never shown
              </span>
            )}
          </p>
          <ul className="mt-4">
            {state.result.requirements.map((row) => (
              <RequirementRow key={row.requirement} row={row} />
            ))}
          </ul>
          <div className="mt-4 flex items-center justify-between gap-4">
            <p className="text-xs leading-relaxed text-ink-faint">
              Anchored to this posting only — see the{" "}
              <a
                href="/methodology"
                className="text-accent hover:text-accent-hover"
              >
                methodology
              </a>
              . A missing requirement isn&apos;t an instruction to add keywords:
              claim it only if you have the work to back it.
            </p>
            <button
              onClick={() => setState({ status: "idle" })}
              className="shrink-0 font-mono text-xs text-ink-faint transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              match another posting
            </button>
          </div>
        </>
      )}
    </section>
  );
}

"use client";

import { useState } from "react";
import { ApiError, reviseBullet, type Finding } from "@/lib/api";

/* Fix flow (Phase 4a): tighten a flagged bullet in the user's own voice.
   We ask what they actually did; the suggestion composes only from their
   bullet + answers (fact-guarded server-side); nothing applies without
   their explicit approval. */

export interface ApprovedFix {
  where: string; // role label
  rule: string;
  original: string;
  revised: string;
}

/* Rules the flow covers, with their follow-up questions. Empty array =
   mechanical fix, no questions needed. Role-level rules (no-metric) are
   deliberately absent — they don't point at one bullet. */
export const FIX_QUESTIONS: Record<string, string[]> = {
  "weak-opener": [
    "What changed because of this work — the outcome, in your words?",
  ],
  "responsibility-phrasing": [
    "What changed because of this work — the outcome, in your words?",
  ],
  "vague-claim": [
    "What's the concrete evidence — a number, scale, or specific example?",
  ],
  "fragment-bullet": ["What did you actually do here, in a full sentence?"],
  "summary-buzzword": [
    "What concrete facts back this up — years, stack, scale, domain?",
  ],
  "summary-length": [],
  "long-bullet": [],
  "first-person": [],
  "tense-inconsistent": [],
};

type Phase =
  | { step: "closed" }
  | { step: "asking" }
  | { step: "suggesting" }
  | { step: "suggested"; revised: string }
  | { step: "approved"; revised: string }
  | { step: "error"; message: string };

export function FixPanel({
  finding,
  bullet,
  roleLabel,
  onApprove,
}: {
  finding: Finding;
  bullet: string;
  roleLabel: string;
  onApprove: (fix: ApprovedFix) => void;
}) {
  const questions = finding.rule ? FIX_QUESTIONS[finding.rule] : undefined;
  const [phase, setPhase] = useState<Phase>({ step: "closed" });
  const [answers, setAnswers] = useState<string[]>(
    () => questions?.map(() => "") ?? [],
  );

  if (!finding.rule || questions === undefined) return null;
  const rule = finding.rule;

  async function suggest() {
    setPhase({ step: "suggesting" });
    try {
      const result = await reviseBullet(
        rule,
        bullet,
        answers.filter((a) => a.trim()),
        roleLabel,
      );
      setPhase({ step: "suggested", revised: result.revised });
    } catch (err) {
      setPhase({
        step: "error",
        message:
          err instanceof ApiError
            ? err.message
            : "The suggestion couldn't be generated — try again.",
      });
    }
  }

  if (phase.step === "closed") {
    return (
      <button
        onClick={() =>
          questions.length > 0 ? setPhase({ step: "asking" }) : suggest()
        }
        className="mt-1 font-mono text-xs tracking-[0.02em] text-accent transition-colors duration-120 ease-out hover:text-accent-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
      >
        fix this →
      </button>
    );
  }

  if (phase.step === "approved") {
    return (
      <p className="mt-1 font-mono text-xs tracking-[0.02em] text-good">
        ✓ added to your changes
      </p>
    );
  }

  return (
    <div className="mt-2 rounded-md border border-line bg-elevated p-3">
      {phase.step === "asking" && (
        <>
          {questions.map((q, i) => (
            <div key={q} className={i > 0 ? "mt-3" : ""}>
              <label className="mb-1 block text-xs leading-relaxed text-ink-soft">
                {q}
              </label>
              <textarea
                value={answers[i]}
                onChange={(e) =>
                  setAnswers((prev) =>
                    prev.map((a, j) => (j === i ? e.target.value : a)),
                  )
                }
                rows={2}
                className="w-full rounded-sm border border-line bg-surface p-2 text-sm leading-relaxed text-ink placeholder:text-ink-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                placeholder="In your own words — this is the only material we'll use."
              />
            </div>
          ))}
          <div className="mt-2 flex items-center gap-3">
            <button
              onClick={suggest}
              disabled={questions.length > 0 && answers.every((a) => !a.trim())}
              className="rounded-sm border border-line-strong px-3 py-1 font-mono text-xs font-medium text-ink transition-colors duration-120 ease-out hover:bg-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:pointer-events-none disabled:opacity-50"
            >
              suggest a fix
            </button>
            <button
              onClick={() => setPhase({ step: "closed" })}
              className="font-mono text-xs text-ink-faint hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              cancel
            </button>
          </div>
        </>
      )}

      {phase.step === "suggesting" && (
        <p className="flex items-center gap-2 text-sm text-ink-soft">
          <span className="pulse-soft h-2 w-2 rounded-full bg-accent" />
          Tightening your words — nothing you didn&apos;t say.
        </p>
      )}

      {phase.step === "suggested" && (
        <>
          <p className="text-sm leading-relaxed text-ink-faint line-through decoration-line-strong">
            {bullet}
          </p>
          <p className="mt-1.5 border-l-2 border-accent pl-3 text-sm leading-relaxed text-ink">
            {phase.revised}
          </p>
          <div className="mt-2 flex items-center gap-3">
            <button
              onClick={() => {
                onApprove({
                  where: roleLabel,
                  rule,
                  original: bullet,
                  revised: phase.revised,
                });
                setPhase({ step: "approved", revised: phase.revised });
              }}
              className="rounded-sm border border-line-strong px-3 py-1 font-mono text-xs font-medium text-ink transition-colors duration-120 ease-out hover:bg-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              use this
            </button>
            <button
              onClick={suggest}
              className="font-mono text-xs text-ink-soft hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              try again
            </button>
            <button
              onClick={() => setPhase({ step: "closed" })}
              className="font-mono text-xs text-ink-faint hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              discard
            </button>
          </div>
          <p className="mt-2 text-xs leading-relaxed text-ink-faint">
            Composed only from your bullet and your answers — suggestions that
            invent a number are rejected automatically.
          </p>
        </>
      )}

      {phase.step === "error" && (
        <>
          <p className="text-sm leading-relaxed text-ink">{phase.message}</p>
          <div className="mt-2 flex items-center gap-3">
            <button
              onClick={() =>
                questions.length > 0 ? setPhase({ step: "asking" }) : suggest()
              }
              className="rounded-sm border border-line-strong px-3 py-1 font-mono text-xs font-medium text-ink transition-colors duration-120 ease-out hover:bg-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              try again
            </button>
            <button
              onClick={() => setPhase({ step: "closed" })}
              className="font-mono text-xs text-ink-faint hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              cancel
            </button>
          </div>
        </>
      )}
    </div>
  );
}

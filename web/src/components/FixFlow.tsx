"use client";

import { useState } from "react";
import { ApiError, reviseBullet, type Finding } from "@/lib/api";

/* Fix flow (Phase 4a), styled as the action rows of a diagnostic card (5b).
   Two speeds, same as the landing demo: substance rules ask one question
   and show "Tighten my words"; mechanical rules are a one-click "Quick fix".
   Suggestions compose only from the user's material (fact-guarded server
   side) and nothing applies without approval. */

export interface ApprovedFix {
  where: string; // role label
  rule: string;
  original: string;
  revised: string;
}

/* Rules the flow covers, with their follow-up questions. Empty array =
   mechanical fix, no questions needed. Role-level rules (no-metric) are
   deliberately absent. They don't point at one bullet. */
export const FIX_QUESTIONS: Record<string, string[]> = {
  "weak-opener": ["What changed because of this work, in your words?"],
  "responsibility-phrasing": [
    "What changed because of this work, in your words?",
  ],
  "vague-claim": ["What's the concrete evidence? A number, scale, or example."],
  "fragment-bullet": ["What did you actually do here, in a full sentence?"],
  "summary-buzzword": ["What facts back this up? Years, stack, scale, domain."],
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
  | { step: "error"; message: string };

const actionRow =
  "block w-full border-t border-line px-4 py-2 text-left font-mono text-xs text-accent transition-colors duration-120 ease-out hover:bg-accent/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent";
const quietButton =
  "font-mono text-xs text-ink-faint transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent";

export function FixPanel({
  finding,
  bullet,
  roleLabel,
  approved,
  onApprove,
}: {
  finding: Finding;
  bullet: string;
  roleLabel: string;
  // Approval lives with the page's fixes list, not here: reverting a fix
  // from the changelog flips this row back to its action state.
  approved: boolean;
  onApprove: (fix: ApprovedFix) => void;
}) {
  const questions = finding.rule ? FIX_QUESTIONS[finding.rule] : undefined;
  const [phase, setPhase] = useState<Phase>({ step: "closed" });
  const [answers, setAnswers] = useState<string[]>(
    () => questions?.map(() => "") ?? [],
  );

  if (!finding.rule || questions === undefined) return null;
  const rule = finding.rule;
  const mechanical = questions.length === 0;

  if (approved) {
    return (
      <p className="border-t border-line px-4 py-2 font-mono text-xs text-good">
        ✓ in your changes
      </p>
    );
  }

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
            : "The suggestion couldn't be generated. Try again.",
      });
    }
  }

  if (phase.step === "closed") {
    return (
      <button
        onClick={() => (mechanical ? suggest() : setPhase({ step: "asking" }))}
        className={actionRow}
      >
        {mechanical ? "Quick fix →" : "Tighten my words →"}
      </button>
    );
  }

  return (
    <div className="border-t border-line px-4 py-3">
      {phase.step === "asking" && (
        <>
          {questions.map((q, i) => (
            <div key={q} className={i > 0 ? "mt-3" : ""}>
              <label className="mb-1 block font-mono text-xs leading-relaxed text-ink-faint">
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
                className="w-full rounded-sm border border-line bg-surface p-2 font-mono text-xs leading-relaxed text-ink placeholder:text-ink-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                placeholder="In your own words. This is the only material we use."
              />
            </div>
          ))}
          <div className="mt-2 flex items-center gap-4">
            <button
              onClick={suggest}
              disabled={answers.every((a) => !a.trim())}
              className="rounded-sm border border-line-strong px-3 py-1 font-mono text-xs font-medium text-ink transition-colors duration-120 ease-out hover:bg-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:pointer-events-none disabled:opacity-50"
            >
              Tighten my words →
            </button>
            <button
              onClick={() => setPhase({ step: "closed" })}
              className={quietButton}
            >
              cancel
            </button>
          </div>
        </>
      )}

      {phase.step === "suggesting" && (
        <p className="flex items-center gap-2 font-mono text-xs text-ink-soft">
          <span className="pulse-soft h-2 w-2 rounded-full bg-accent" />
          Tightening your words. Nothing you didn&apos;t say.
        </p>
      )}

      {phase.step === "suggested" && (
        <>
          <p className="font-mono text-xs leading-relaxed text-ink-faint line-through decoration-line-strong">
            {bullet}
          </p>
          <p className="mt-1.5 border-l-2 border-good pl-3 font-mono text-xs leading-relaxed text-ink">
            {phase.revised}
          </p>
          <div className="mt-2 flex items-center gap-4">
            <button
              onClick={() => {
                onApprove({
                  where: roleLabel,
                  rule,
                  original: bullet,
                  revised: phase.revised,
                });
                // the approved rendering is prop-driven; reset for a redo
                // after a potential revert
                setPhase({ step: "closed" });
              }}
              className="rounded-sm border border-line-strong px-3 py-1 font-mono text-xs font-medium text-ink transition-colors duration-120 ease-out hover:bg-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              use this
            </button>
            <button onClick={suggest} className={quietButton}>
              try again
            </button>
            <button
              onClick={() => setPhase({ step: "closed" })}
              className={quietButton}
            >
              discard
            </button>
          </div>
          <p className="mt-2 text-xs leading-relaxed text-ink-faint">
            Built only from your bullet and answers. Invented numbers get
            rejected.
          </p>
        </>
      )}

      {phase.step === "error" && (
        <>
          <p className="font-mono text-xs leading-relaxed text-ink">
            {phase.message}
          </p>
          <div className="mt-2 flex items-center gap-4">
            <button
              onClick={() =>
                mechanical ? suggest() : setPhase({ step: "asking" })
              }
              className="rounded-sm border border-line-strong px-3 py-1 font-mono text-xs font-medium text-ink transition-colors duration-120 ease-out hover:bg-surface focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              try again
            </button>
            <button
              onClick={() => setPhase({ step: "closed" })}
              className={quietButton}
            >
              cancel
            </button>
          </div>
        </>
      )}
    </div>
  );
}

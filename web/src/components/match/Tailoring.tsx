"use client";

import type { TailorStep } from "@/lib/api";
import { useReportEdits } from "@/components/report/ReportEdits";
import { quietAction, smallOutlineButton } from "@/components/ui/styles";
import { clip } from "./clip";

/* Changes that aim the CV at this job using only its own lines: move the
   bullets the job cares about up, cut one it doesn't, or open a line the
   user might add something to. Nothing here writes words. */
export function Tailoring({ steps }: { steps: TailorStep[] }) {
  if (steps.length === 0) return null;
  return (
    <div className="mt-6">
      <p className="text-sm font-medium text-ink">Tailor your CV</p>
      <ul className="mt-3 divide-y divide-line rounded-md border border-line bg-base">
        {steps.map((step) => (
          <li
            key={`${step.kind}|${step.where}|${step.title}|${step.source ?? ""}`}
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
            <StepAction step={step} />
          </li>
        ))}
      </ul>
    </div>
  );
}

function sameOrder(a: string[] | undefined, b: string[]): boolean {
  return !!a && a.length === b.length && a.every((text, i) => text === b[i]);
}

// One button per step; once applied, it turns into its undo.
function StepAction({ step }: { step: TailorStep }) {
  const edits = useReportEdits();

  if (step.kind === "move-up") {
    return sameOrder(edits.bulletOrder[step.where], step.order) ? (
      <button
        type="button"
        className={quietAction}
        onClick={() => edits.reorderBullets(step.where, null)}
      >
        moved · undo
      </button>
    ) : (
      <button
        type="button"
        className={smallOutlineButton}
        onClick={() => edits.reorderBullets(step.where, step.order)}
      >
        move
      </button>
    );
  }

  const source = step.source;
  if (!source) return null;

  if (step.kind === "cut") {
    const cut = edits.fixes.find(
      (f) => f.original === source && f.where === step.where && !f.revised,
    );
    return cut ? (
      <button
        type="button"
        className={quietAction}
        onClick={() => edits.revertFix(cut)}
      >
        cut · undo
      </button>
    ) : (
      <button
        type="button"
        className={smallOutlineButton}
        onClick={() =>
          edits.addFix({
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
      className={smallOutlineButton}
      onClick={() => edits.openLine({ where: step.where, source })}
    >
      edit
    </button>
  );
}

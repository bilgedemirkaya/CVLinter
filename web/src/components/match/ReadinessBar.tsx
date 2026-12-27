import type { Readiness } from "@/lib/api";

const LOOK: Record<
  Readiness["label"],
  { label: string; bar: string; text: string }
> = {
  apply: { label: "Apply", bar: "bg-good", text: "text-good" },
  stretch: { label: "Stretch", bar: "bg-warn", text: "text-warn" },
  // a verdict on the fit, not the person: red stays on the bar
  mismatch: { label: "Mismatch", bar: "bg-error", text: "text-ink" },
};

// Ten cells filled up to the score: a thermometer, not a grade.
export function ReadinessBar({
  readiness,
  previous,
}: {
  readiness: Readiness;
  previous: number | null; // the score before the last re-check
}) {
  const look = LOOK[readiness.label];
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
    </div>
  );
}

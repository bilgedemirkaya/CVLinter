import type { Finding } from "@/lib/api";

/* The one-sentence answer to "did my CV survive?", the headline of the
   report header. Counts parse-lane findings only; exact severity tallies
   live in the worklist, so this line carries no chips or repeats. */

export function VerdictLine({ signals }: { signals: Finding[] }) {
  const errors = signals.filter((s) => s.severity === "error").length;
  const warnings = signals.filter((s) => s.severity === "warning").length;

  const lead =
    errors + warnings === 0
      ? "Read cleanly. Your layout is doing its job."
      : errors > 0
        ? `The software read most of your CV. ${errors} ${errors === 1 ? "part" : "parts"} came out wrong${warnings > 0 ? `, ${warnings} more worth a look` : ""}.`
        : `Nothing came out clearly wrong, but ${warnings} ${warnings === 1 ? "part is" : "parts are"} worth double-checking.`;

  return (
    <h1 className="text-xl font-semibold leading-relaxed tracking-tight text-ink">
      {lead}
    </h1>
  );
}

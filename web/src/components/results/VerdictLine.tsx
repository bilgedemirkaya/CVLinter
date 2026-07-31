import type { Finding } from "@/lib/api";

/* The one-sentence answer to "did my CV survive?" — always the first thing
   on the results page. Counts parse-lane findings only; content lint has
   its own tally in the worklist. */

export function VerdictLine({ signals }: { signals: Finding[] }) {
  const errors = signals.filter((s) => s.severity === "error").length;
  const warnings = signals.filter((s) => s.severity === "warning").length;
  const infos = signals.filter((s) => s.severity === "info").length;

  if (errors + warnings === 0) {
    return (
      <p className="flex items-start gap-2 font-mono text-sm text-ink-faint">
        <span className="mt-[6px] h-2 w-2 shrink-0 rounded-full bg-good" />
        Cleanly parsed. Your formatting is doing its job.
      </p>
    );
  }

  const lead =
    errors > 0
      ? `The ATS got most of your CV. ${errors} ${errors === 1 ? "field" : "fields"} came out wrong${warnings > 0 ? `, ${warnings} more worth a look` : ""}.`
      : `Nothing came out plainly wrong, but ${warnings} ${warnings === 1 ? "field is" : "fields are"} worth double-checking.`;

  const items: { count: number; label: string; dot: string }[] = [
    { count: errors, label: "parsed wrong", dot: "bg-error" },
    { count: warnings, label: "double-check", dot: "bg-warn" },
    {
      count: infos,
      label: infos === 1 ? "quiet note" : "quiet notes",
      dot: "bg-info",
    },
  ];

  return (
    <div>
      <p className="text-lg leading-relaxed text-ink">{lead}</p>
      <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1">
        {items
          .filter((item) => item.count > 0)
          .map((item) => (
            <span
              key={item.label}
              className="flex items-center gap-2 font-mono text-xs tracking-[0.02em] text-ink-soft"
            >
              <span className={`h-2 w-2 rounded-full ${item.dot}`} />
              <span className="tabular-nums">{item.count}</span> {item.label}
            </span>
          ))}
      </div>
    </div>
  );
}

import type { MatchStatus, MatchedAsk } from "@/lib/api";
import { clip } from "./clip";

/* Each thing the post asks for, its group, and the CV lines behind it. The
   server decides the group and checks it against the cited lines, so a row
   never claims more than the CV shows. */

const GROUPS: Record<MatchStatus, { label: string; tone: string }> = {
  have: { label: "You have it", tone: "border-good/40 bg-good/10 text-good" },
  close: { label: "Close match", tone: "border-info/40 bg-info/10 text-info" },
  listed: {
    label: "Listed, not shown",
    tone: "border-warn/40 bg-warn/10 text-warn",
  },
  missing: {
    label: "Not in your CV",
    tone: "border-error/40 bg-error/10 text-error",
  },
};

export function AskList({ asks }: { asks: MatchedAsk[] }) {
  return (
    <>
      <p className="mt-6 text-sm font-medium text-ink">What it asks for</p>
      <ul className="mt-2 divide-y divide-line border-y border-line text-sm">
        {asks.map((row) => (
          <li key={row.ask} className="py-3">
            <div className="flex items-start justify-between gap-3">
              <p className="text-ink">
                {row.ask}
                {!row.required && (
                  <span className="ml-2 font-mono text-xs text-ink-faint">
                    nice to have
                  </span>
                )}
              </p>
              <span
                className={`shrink-0 whitespace-nowrap rounded border px-1.5 py-0.5 font-mono text-xs ${GROUPS[row.status].tone}`}
              >
                {GROUPS[row.status].label}
              </span>
            </div>
            <div className="mt-1.5">
              <Proof row={row} />
            </div>
          </li>
        ))}
      </ul>
    </>
  );
}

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
          &ldquo;{clip(line.text, 140)}&rdquo;{" "}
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

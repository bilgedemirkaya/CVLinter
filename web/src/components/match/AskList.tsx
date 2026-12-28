"use client";

import type { Finding, MatchStatus, MatchedAsk } from "@/lib/api";
import { useReportEdits } from "@/components/report/ReportEdits";
import { eyebrow } from "@/components/ui/styles";
import { clip } from "./clip";

/* Each thing the post asks for, its group, and the CV lines behind it. The
   server decides the group and checks it against the cited lines, so a row
   never claims more than the CV shows. Gaps come first, so the top of the
   list is the work to do; each gap carries its own next step. */

// A mark and a word for each group, on a tinted pill: the colour is never
// the only signal.
const GROUPS: Record<
  MatchStatus,
  { mark: string; label: string; tone: string }
> = {
  missing: {
    mark: "✗",
    label: "not in your CV",
    tone: "bg-error/10 text-error",
  },
  listed: {
    mark: "~",
    label: "listed, not shown",
    tone: "bg-warn/10 text-warn",
  },
  close: { mark: "~", label: "close match", tone: "bg-info/10 text-info" },
  have: { mark: "✓", label: "you have it", tone: "bg-good/10 text-good" },
};

const ORDER = Object.keys(GROUPS) as MatchStatus[];

// Gaps first; within a group, what the job requires before nice-to-haves.
function byGap(a: MatchedAsk, b: MatchedAsk): number {
  return (
    ORDER.indexOf(a.status) - ORDER.indexOf(b.status) ||
    Number(b.required) - Number(a.required)
  );
}

export function AskList({
  asks,
  findings,
}: {
  asks: MatchedAsk[];
  findings: Finding[];
}) {
  // lines the writing checks called a claim with no proof: they still
  // show the skill, but a reader may not believe them yet
  const unproven = new Set(
    findings
      .filter((f) => f.rule === "vague-claim")
      .map((f) => f.detected_value),
  );
  return (
    <div className="mt-6">
      <p className={eyebrow}>What it asks for</p>
      <ul className="mt-2 divide-y divide-line border-y border-line text-sm">
        {[...asks].sort(byGap).map((row) => {
          const group = GROUPS[row.status];
          return (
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
                  className={`shrink-0 whitespace-nowrap rounded-full px-2.5 py-0.5 font-mono text-xs ${group.tone}`}
                >
                  <span className="mr-1.5" aria-hidden>
                    {group.mark}
                  </span>
                  {group.label}
                </span>
              </div>
              <div className="mt-1.5">
                <Proof row={row} unproven={unproven} />
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function Proof({ row, unproven }: { row: MatchedAsk; unproven: Set<string> }) {
  const { highlightLine } = useReportEdits();
  return (
    <div className="space-y-2">
      {row.status === "close" && row.similar && (
        <p className="text-ink">
          You used <span className="font-medium">{row.similar}</span>.
        </p>
      )}
      {/* pointing at a quoted line lights it up in the CV beside the
          panel */}
      {row.lines.map((line) => (
        <p
          key={line.index}
          tabIndex={0}
          onMouseEnter={() => highlightLine(line.text)}
          onMouseLeave={() => highlightLine(null)}
          onFocus={() => highlightLine(line.text)}
          onBlur={() => highlightLine(null)}
          className="rounded-sm text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          &ldquo;{clip(line.text, 140)}&rdquo;{" "}
          <span className="font-mono text-xs text-ink-faint">{line.where}</span>
          {row.status === "have" && unproven.has(line.text) && (
            <span className="ml-2 font-mono text-xs text-warn">
              no proof in this line yet
            </span>
          )}
        </p>
      ))}
      {row.lines.length === 0 && <p className="text-ink-soft">{row.note}</p>}
      {row.next_step && (
        <p className="text-ink-soft">
          <span className="mr-2 inline-block rounded-full bg-accent/15 px-2.5 py-0.5 font-mono text-xs font-medium text-accent">
            next step
          </span>
          {row.next_step}
        </p>
      )}
    </div>
  );
}

"use client";

import { useState } from "react";
import Link from "next/link";
import type { ParseScore, Reader } from "@/lib/api";
import { inlineAction } from "@/components/ui/styles";

/* The read score: one plain line (how many sections software reads with
   nothing lost), with the 0-100 and the per-section bars behind "details".
   It isn't the main event: the problems it counts are flagged on the CV
   itself. The breakdown stays one click away, so the number is never a
   black box. When our backup reader stood in for Affinda, the line says so:
   it likely reads better than hiring software, so the score flatters. */

function textColor(value: number) {
  if (value >= 90) return "text-good";
  if (value >= 60) return "text-warn";
  return "text-error";
}

function barColor(value: number) {
  if (value >= 90) return "bg-good";
  if (value >= 60) return "bg-warn";
  return "bg-error";
}

function Bar({ value }: { value: number }) {
  return (
    <div className="h-1.5 min-w-0 flex-1 overflow-hidden rounded-full bg-elevated">
      <div
        className={`h-full rounded-full ${barColor(value)}`}
        style={{ width: `${value}%` }}
      />
    </div>
  );
}

// A section reads cleanly when nothing in it cost a point.
function cleanSections(score: ParseScore) {
  return score.sections.filter((s) => s.deductions.length === 0).length;
}

export function ScoreCard({
  score,
  reader,
}: {
  score: ParseScore;
  reader: Reader;
}) {
  const [open, setOpen] = useState(false);
  const [expanded, setExpanded] = useState<Set<string>>(new Set());

  function toggle(section: string) {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(section)) next.delete(section);
      else next.add(section);
      return next;
    });
  }

  const clean = cleanSections(score);
  const total = score.sections.length;

  return (
    <section>
      <p className="text-sm text-ink-soft">
        {clean === total ? (
          <>
            Software reads{" "}
            <span className="font-semibold text-good">every section</span> of
            this CV cleanly.
          </>
        ) : (
          <>
            Software reads{" "}
            <span
              className={`font-mono font-semibold tabular-nums ${textColor(score.overall)}`}
            >
              {clean} of {total}
            </span>{" "}
            sections cleanly.
          </>
        )}{" "}
        <button
          type="button"
          aria-expanded={open}
          onClick={() => setOpen((v) => !v)}
          className={inlineAction}
        >
          {open ? "hide" : "details"}
        </button>
        {" · "}
        <Link href="/guide#score" className={inlineAction}>
          how
        </Link>
      </p>
      {reader === "own" && (
        <p className="mt-1 text-xs text-ink-faint">
          Read by our backup reader. Hiring software may read this CV worse.
        </p>
      )}

      {open && (
        <div className="mt-3 max-w-xl space-y-2">
          <p className="text-xs text-ink-soft">
            Read score{" "}
            <span
              className={`font-mono font-semibold tabular-nums ${textColor(score.overall)}`}
            >
              {score.overall}/100
            </span>
            , by section:
          </p>
          {score.sections.map((section) => (
            <div key={section.section}>
              <div className="flex items-center gap-3 font-mono text-xs">
                <span className="w-20 shrink-0 text-ink-soft">
                  {section.section}
                </span>
                <Bar value={section.score} />
                <span className="w-8 shrink-0 text-right tabular-nums text-ink">
                  {section.score}
                </span>
                {section.deductions.length > 0 ? (
                  <button
                    onClick={() => toggle(section.section)}
                    className="w-10 shrink-0 text-left text-ink-faint transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  >
                    {expanded.has(section.section) ? "hide" : "why?"}
                  </button>
                ) : (
                  <span className="w-10 shrink-0" aria-hidden />
                )}
              </div>
              {section.deductions.length > 0 &&
                expanded.has(section.section) && (
                  <ul className="mb-1 ml-4 mt-1 space-y-0.5">
                    {section.deductions.map((d, i) => (
                      <li
                        key={i}
                        className="flex gap-2 text-xs leading-relaxed text-ink-faint"
                      >
                        <span className="shrink-0 font-mono tabular-nums">
                          −{d.points === 0 ? "<1" : d.points}%
                        </span>
                        <span>{d.message}</span>
                      </li>
                    ))}
                  </ul>
                )}
            </div>
          ))}
          {score.advisories.map((advisory) => (
            <p
              key={advisory}
              className="flex gap-2 text-xs leading-relaxed text-ink-faint"
            >
              <span className="mt-[5px] h-2 w-2 shrink-0 rounded-full bg-info" />
              {advisory}
            </p>
          ))}
        </div>
      )}
    </section>
  );
}

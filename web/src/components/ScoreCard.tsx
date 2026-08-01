"use client";

import { useState } from "react";
import Link from "next/link";
import type { ParseScore } from "@/lib/api";

/* The parse score: one overall number out of 100 and a plain bar per
   section — no letter grades, no weight jargon (the weights live on
   /methodology). The breakdown IS the interface — no black-box number.
   Deduction rows collapse behind each section: the same findings sit in
   the worklist below, so here they explain the number on demand. */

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

export function ScoreCard({ score }: { score: ParseScore }) {
  const [expanded, setExpanded] = useState<Set<string>>(new Set());

  function toggle(section: string) {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(section)) next.delete(section);
      else next.add(section);
      return next;
    });
  }

  return (
    <section className="mb-8 rounded-lg border border-line bg-surface p-6">
      <div className="flex flex-col gap-6 sm:flex-row sm:items-start">
        <div className="shrink-0 sm:w-44">
          <h3 className="mb-2 font-mono text-xs uppercase tracking-[0.02em] text-ink-faint">
            Parse score
          </h3>
          <p className="font-mono text-5xl font-semibold tabular-nums text-ink">
            {score.overall}
            <span className="ml-1 text-2xl font-normal text-ink-faint">
              /100
            </span>
          </p>
          <p className="mt-2 text-xs leading-relaxed text-ink-faint">
            How well this CV survives ATS extraction. Not how good the CV is.
          </p>
          <Link
            href="/methodology"
            className="mt-3 inline-block font-mono text-xs text-accent hover:text-accent-hover"
          >
            how this is calculated →
          </Link>
        </div>

        <div className="min-w-0 flex-1 space-y-3">
          {score.sections.map((section) => (
            <div key={section.section}>
              <div className="flex items-center gap-3 font-mono text-sm">
                <span className="w-24 shrink-0 text-ink-soft">
                  {section.section}
                </span>
                <Bar value={section.score} />
                <span className="w-8 shrink-0 text-right tabular-nums text-ink">
                  {section.score}
                </span>
                {section.deductions.length > 0 ? (
                  <button
                    onClick={() => toggle(section.section)}
                    className="w-24 shrink-0 text-left text-xs text-ink-faint transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  >
                    {expanded.has(section.section) ? "hide" : `why not 100? ▸`}
                  </button>
                ) : (
                  <span className="w-24 shrink-0" aria-hidden />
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
          <p className="pt-1 text-right font-mono text-xs text-ink-faint">
            {score.method_version}
          </p>
        </div>
      </div>
    </section>
  );
}

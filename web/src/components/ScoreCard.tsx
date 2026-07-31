"use client";

import { useState } from "react";
import Link from "next/link";
import type { ParseScore } from "@/lib/api";

/* The parse score: one overall number, per-section grades, and every lost
   point itemized. The breakdown IS the interface — no black-box number.
   Deduction rows collapse behind each section grade: the same findings sit
   in the worklist below, so here they explain the number on demand. */

function gradeDot(grade: string) {
  if (grade === "A" || grade === "B") return "bg-good";
  if (grade === "C") return "bg-warn";
  return "bg-error";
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
            <span className="ml-2 text-2xl text-ink-soft">{score.grade}</span>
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
              <div className="flex items-center gap-2 font-mono text-sm">
                <span
                  className={`h-2 w-2 shrink-0 rounded-full ${gradeDot(section.grade)}`}
                />
                <span className="w-24 text-ink-soft">{section.section}</span>
                <span className="tabular-nums text-ink">
                  {section.score}
                  <span className="text-ink-faint">/100</span>
                </span>
                <span className="text-ink-soft">{section.grade}</span>
                {section.deductions.length > 0 && (
                  <button
                    onClick={() => toggle(section.section)}
                    className="text-xs text-ink-faint transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                  >
                    {expanded.has(section.section)
                      ? "hide"
                      : `${section.deductions.length} deduction${section.deductions.length === 1 ? "" : "s"} ▸`}
                  </button>
                )}
                <span className="ml-auto text-xs text-ink-faint">
                  weight {Math.round(section.weight * 100)}%
                </span>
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

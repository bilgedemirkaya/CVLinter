"use client";

import { useState } from "react";
import { Eyebrow } from "@/components/Eyebrow";
import type { ApprovedFix } from "@/components/FixFlow";

/* The approved changes from the fix flow, accumulated for the session.
   Download works for any file type — applying the edits stays in the
   user's hands (and their own editor) until the ATS-safe export ships. */

function downloadChangeList(fixes: ApprovedFix[]) {
  const lines = [
    "# Cvlinter — your approved changes",
    "",
    "Every line below was approved by you and composed only from your own",
    "words. Apply them in your CV editor of choice.",
    "",
  ];
  for (const fix of fixes) {
    lines.push(
      `## ${fix.where}`,
      "",
      `- before: ${fix.original}`,
      `- after:  ${fix.revised}`,
      "",
    );
  }
  const blob = new Blob([lines.join("\n")], { type: "text/markdown" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "cvlinter-changes.md";
  a.click();
  URL.revokeObjectURL(url);
}

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <button
      onClick={async () => {
        await navigator.clipboard.writeText(text);
        setCopied(true);
        setTimeout(() => setCopied(false), 1500);
      }}
      className="shrink-0 font-mono text-xs text-ink-faint transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
    >
      {copied ? "copied" : "copy"}
    </button>
  );
}

export function ChangesPanel({ fixes }: { fixes: ApprovedFix[] }) {
  return (
    <section className="mb-8 rounded-lg border border-line bg-surface p-6">
      <div className="flex items-start justify-between gap-4">
        <Eyebrow>
          Your changes{" "}
          <span className="tabular-nums text-ink-soft">({fixes.length})</span>
        </Eyebrow>
        <button
          onClick={() => downloadChangeList(fixes)}
          className="shrink-0 rounded-md border border-line-strong px-3 py-1.5 font-mono text-xs font-medium text-ink transition-colors duration-120 ease-out hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          download change list
        </button>
      </div>
      <ul className="space-y-3">
        {fixes.map((fix, i) => (
          <li
            key={i}
            className={i > 0 ? "border-t border-line pt-3" : undefined}
          >
            <p className="mb-1 font-mono text-xs tracking-[0.02em] text-ink-faint">
              {fix.where}
            </p>
            <p className="text-sm leading-relaxed text-ink-faint line-through decoration-line-strong">
              {fix.original}
            </p>
            <div className="mt-1 flex items-start justify-between gap-3">
              <p className="border-l-2 border-good pl-3 text-sm leading-relaxed text-ink">
                {fix.revised}
              </p>
              <CopyButton text={fix.revised} />
            </div>
          </li>
        ))}
      </ul>
      <p className="mt-4 text-xs leading-relaxed text-ink-faint">
        Every change here was approved by you, composed only from your own
        words. Apply them in your editor, or use the ATS-safe PDF button above —
        it exports your CV with every approved fix applied.
      </p>
    </section>
  );
}

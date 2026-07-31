"use client";

import { useEffect, useRef, useState } from "react";
import { Eyebrow } from "@/components/Eyebrow";

/* The JD decision gate: paste the posting you're targeting, or skip.
   Shown while the CV parses (the report waits for the choice) and again
   from the report if the user skipped and changes their mind. */

export function JDModal({
  subtitle,
  skipLabel,
  onSubmit,
  onSkip,
}: {
  subtitle: string;
  skipLabel: string;
  onSubmit: (jd: string) => void;
  onSkip: () => void;
}) {
  const [jd, setJd] = useState("");
  const taRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    taRef.current?.focus();
  }, []);

  const trimmed = jd.trim();

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Match against a job description"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 px-6"
    >
      <div className="w-full max-w-xl rounded-lg border border-line bg-surface p-6">
        <Eyebrow>Match against a job description</Eyebrow>
        <p className="mb-3 text-sm leading-relaxed text-ink-soft">{subtitle}</p>
        <textarea
          ref={taRef}
          value={jd}
          onChange={(e) => setJd(e.target.value)}
          rows={7}
          placeholder="Paste the job description here…"
          aria-label="Job description"
          className="w-full rounded-md border border-line bg-elevated p-3 text-sm leading-relaxed text-ink placeholder:text-ink-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        />
        <div className="mt-3 flex flex-wrap items-center gap-4">
          <button
            onClick={() => onSubmit(trimmed)}
            disabled={trimmed.length < 100}
            className="rounded-md border border-line-strong px-4 py-2 font-mono text-sm font-medium text-ink transition-colors duration-120 ease-out hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base disabled:pointer-events-none disabled:opacity-50"
          >
            use this posting
          </button>
          <button
            onClick={onSkip}
            className="font-mono text-xs tracking-[0.02em] text-ink-faint transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {skipLabel}
          </button>
          {trimmed.length > 0 && trimmed.length < 100 && (
            <span className="font-mono text-xs text-ink-faint">
              paste the full posting
            </span>
          )}
        </div>
      </div>
    </div>
  );
}

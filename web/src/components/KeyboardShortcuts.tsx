"use client";

import { useEffect, useState } from "react";

const SHORTCUTS: [string, string][] = [
  ["u", "upload a CV"],
  ["?", "toggle this panel"],
];

/* A keycap in the corner instead of a row in the flow: the landing page
   has to fit a laptop screen unscrolled. "u" clicks whatever is marked
   data-kbd="upload". */
export function KeyboardShortcuts() {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      const target = e.target as HTMLElement | null;
      if (
        e.metaKey ||
        e.ctrlKey ||
        e.altKey ||
        target?.tagName === "INPUT" ||
        target?.tagName === "TEXTAREA" ||
        target?.isContentEditable
      ) {
        return;
      }
      if (e.key === "?") setOpen((v) => !v);
      if (e.key === "Escape") setOpen(false);
      if (e.key === "u")
        document.querySelector<HTMLElement>('[data-kbd="upload"]')?.click();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  return (
    <>
      <button
        onClick={() => setOpen((v) => !v)}
        aria-label="Keyboard shortcuts"
        title="keyboard shortcuts (?)"
        className="fixed bottom-3 right-3 z-30 rounded-sm border border-line bg-surface px-1.5 py-0.5 font-mono text-xs text-ink-faint transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
      >
        ?
      </button>
      {open && (
        <div className="fixed bottom-10 right-3 z-30 rounded-lg border border-line bg-surface p-4">
          <p className="mb-2 font-mono text-xs uppercase tracking-[0.02em] text-ink-faint">
            Shortcuts
          </p>
          <ul className="space-y-1">
            {SHORTCUTS.map(([key, action]) => (
              <li key={key} className="flex gap-3 font-mono text-sm">
                <kbd className="w-4 text-center text-accent">{key}</kbd>
                <span className="text-ink-soft">{action}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </>
  );
}

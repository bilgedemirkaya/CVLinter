"use client";

import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { footerLink } from "@/components/ui/styles";
import { isTyping } from "@/lib/keys";

// Each key, and the element that has to be on screen for it to do anything.
const SHORTCUTS: [string, string, string | null][] = [
  ["u", "upload a CV", '[data-kbd="upload"]'],
  ["n", "next problem", '[data-kbd="problems"]'],
  ["p", "previous problem", '[data-kbd="problems"]'],
  ["?", "toggle this panel", null],
];

// the pages with an upload box or a CV editor on them
const PAGES = ["/", "/sample"];

function onScreen(): [string, string][] {
  return SHORTCUTS.filter(
    ([, , target]) => !target || document.querySelector(target),
  ).map(([key, action]) => [key, action]);
}

/* "? keys" at the end of the footer. The panel lists only the keys that
   work on what's on screen right now. "u" clicks whatever is marked
   data-kbd="upload"; n and p belong to the CV editor. */
export function KeyboardShortcuts() {
  const shown = PAGES.includes(usePathname());
  const [open, setOpen] = useState<[string, string][] | null>(null);

  function toggle() {
    setOpen((current) => (current ? null : onScreen()));
  }

  useEffect(() => {
    if (!shown) return;
    function onKeyDown(e: KeyboardEvent) {
      if (isTyping(e)) return;
      if (e.key === "?") toggle();
      if (e.key === "Escape") setOpen(null);
      if (e.key === "u")
        document.querySelector<HTMLElement>('[data-kbd="upload"]')?.click();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [shown]);

  if (!shown) return null;
  return (
    <>
      <span aria-hidden>·</span>
      <button onClick={toggle} aria-expanded={!!open} className={footerLink}>
        ? keys
      </button>
      {open && (
        <div className="fixed bottom-12 right-3 z-30 rounded-lg border border-line bg-surface p-4">
          <p className="mb-2 font-mono text-xs uppercase tracking-[0.02em] text-ink-faint">
            Shortcuts
          </p>
          <ul className="space-y-1">
            {open.map(([key, action]) => (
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

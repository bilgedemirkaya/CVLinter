"use client";

import { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { footerLink } from "@/components/ui/styles";

const SHORTCUTS: [string, string][] = [
  ["u", "upload a CV"],
  ["n", "next problem"],
  ["p", "previous problem"],
  ["?", "toggle this panel"],
];

/* "? keys" at the end of the footer, on the one page the keys work on.
   A floating keycap used to cover the footer's own links. "u" clicks
   whatever is marked data-kbd="upload"; n and p belong to the CV editor. */
export function KeyboardShortcuts() {
  const onHome = usePathname() === "/";
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!onHome) return;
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
  }, [onHome]);

  if (!onHome) return null;
  return (
    <>
      <span aria-hidden>·</span>
      <button
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        className={footerLink}
      >
        ? keys
      </button>
      {open && (
        <div className="fixed bottom-12 right-3 z-30 rounded-lg border border-line bg-surface p-4">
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

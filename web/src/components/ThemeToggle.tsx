"use client";

import { useEffect, useState } from "react";

/* Light/dark toggle. The OS preference is the default; an explicit choice
   is persisted in localStorage and applied before first paint by the inline
   script in layout.tsx (no flash of the wrong theme). */

const STORAGE_KEY = "cvlinter-theme";

function resolvedTheme(): "light" | "dark" {
  const explicit = document.documentElement.dataset.theme;
  if (explicit === "light" || explicit === "dark") return explicit;
  return window.matchMedia("(prefers-color-scheme: dark)").matches
    ? "dark"
    : "light";
}

export function ThemeToggle() {
  // null until mounted — the server can't know the theme, so the label
  // renders after hydration to avoid a mismatch.
  const [theme, setTheme] = useState<"light" | "dark" | null>(null);

  useEffect(() => {
    setTheme(resolvedTheme());
  }, []);

  function toggle() {
    const next = resolvedTheme() === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = next;
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // private browsing: the choice just won't persist
    }
    setTheme(next);
  }

  return (
    <button
      onClick={toggle}
      aria-label="Switch color theme"
      className="w-16 text-right font-mono text-xs tracking-[0.02em] text-ink-soft transition-colors duration-120 ease-out hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
    >
      {theme === null ? "" : theme === "dark" ? "☀ light" : "☾ dark"}
    </button>
  );
}

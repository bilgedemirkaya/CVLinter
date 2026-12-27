"use client";

import Link from "next/link";
import { ThemeToggle } from "@/components/ThemeToggle";

/* The logo goes home, but a report in progress holds unsaved edits. Rather
   than know about that state, the logo announces the intent and lets the
   page cancel it (page.tsx confirms, then resets). */
function goHome(event: React.MouseEvent) {
  const allowed = window.dispatchEvent(
    new CustomEvent("cvlinter:home", { cancelable: true }),
  );
  if (!allowed) event.preventDefault();
}

export function SiteHeader() {
  return (
    <header className="border-b border-line">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-6 py-4">
        <Link
          href="/"
          onClick={goHome}
          className="font-mono text-sm font-medium tracking-[0.02em] text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          cvlinter<span className="text-accent">_</span>
        </Link>
        <nav className="flex items-center gap-3 font-mono text-xs tracking-[0.02em] sm:gap-6">
          <Link
            href="/guide"
            className="text-ink-soft transition-colors duration-120 ease-out hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            guide
          </Link>
          <Link
            href="/contact"
            className="text-ink-soft transition-colors duration-120 ease-out hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            contact
          </Link>
          <a
            href="https://github.com/bilgedemirkaya/CVLinter"
            target="_blank"
            rel="noopener noreferrer"
            className="text-ink-soft transition-colors duration-120 ease-out hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            github
          </a>
          <ThemeToggle />
        </nav>
      </div>
    </header>
  );
}

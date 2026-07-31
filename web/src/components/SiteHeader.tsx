import Link from "next/link";
import { ThemeToggle } from "@/components/ThemeToggle";

export function SiteHeader() {
  return (
    <header className="border-b border-line">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
        <Link
          href="/"
          className="font-mono text-sm font-medium tracking-[0.02em] text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          cvlinter<span className="text-accent">_</span>
        </Link>
        <nav className="flex items-center gap-6 font-mono text-xs tracking-[0.02em]">
          <Link
            href="/guide"
            className="text-ink-soft transition-colors duration-120 ease-out hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            guide
          </Link>
          <Link
            href="/methodology"
            className="text-ink-soft transition-colors duration-120 ease-out hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            methodology
          </Link>
          <ThemeToggle />
        </nav>
      </div>
    </header>
  );
}

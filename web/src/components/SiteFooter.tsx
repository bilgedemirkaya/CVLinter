import Link from "next/link";

export function SiteFooter() {
  return (
    <footer className="mt-auto border-t border-line">
      <div className="mx-auto flex max-w-6xl flex-col gap-3 px-6 py-4 sm:flex-row sm:items-center sm:justify-between">
        <p className="text-xs leading-relaxed text-ink-faint">
          Built by a fellow engineer who looks for jobs and a working tech
          recruiter who hires engineers.
        </p>
        <div className="flex shrink-0 items-center gap-4 font-mono text-xs tracking-[0.02em] text-ink-faint">
          <Link
            href="/guide"
            className="transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            guide
          </Link>
          <span aria-hidden>·</span>
          <Link
            href="/contact"
            className="transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            contact
          </Link>
          <span aria-hidden>·</span>
          <Link
            href="/privacy"
            className="transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            privacy
          </Link>
        </div>
      </div>
    </footer>
  );
}

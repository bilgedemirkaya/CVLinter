import Link from "next/link";

export function SiteFooter() {
  return (
    <footer className="mt-auto border-t border-line">
      <div className="mx-auto flex max-w-6xl flex-col gap-3 px-6 py-4 sm:flex-row sm:items-center sm:justify-between">
        <p className="text-xs leading-relaxed text-ink-faint">
          Built by an engineer and a tech recruiter.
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
            href="/methodology"
            className="transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            methodology
          </Link>
          <span aria-hidden>·</span>
          <Link
            href="/privacy"
            className="transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            privacy
          </Link>
          <span aria-hidden>·</span>
          <span>parse-score/v2</span>
          <span aria-hidden>·</span>
          <span>jd-match/v2</span>
        </div>
      </div>
    </footer>
  );
}

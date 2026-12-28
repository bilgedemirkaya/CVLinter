import Link from "next/link";
import { Fragment } from "react";
import { KeyboardShortcuts } from "@/components/KeyboardShortcuts";
import { footerLink } from "@/components/ui/styles";
import { COFFEE_URL } from "@/lib/links";

const LINKS = [
  ["/guide", "guide"],
  ["/contact", "contact"],
  ["/privacy", "privacy"],
] as const;

export function SiteFooter() {
  return (
    <footer className="mt-auto border-t border-line">
      <div className="mx-auto flex max-w-6xl justify-end px-6 py-4">
        <div className="flex shrink-0 items-center gap-4 font-mono text-xs tracking-[0.02em] text-ink-faint">
          {LINKS.map(([href, label], i) => (
            <Fragment key={href}>
              {i > 0 && <span aria-hidden>·</span>}
              <Link href={href} className={footerLink}>
                {label}
              </Link>
            </Fragment>
          ))}
          <span aria-hidden>·</span>
          <a
            href={COFFEE_URL}
            target="_blank"
            rel="noopener noreferrer"
            className={footerLink}
          >
            buy me a coffee
          </a>
          <KeyboardShortcuts />
        </div>
      </div>
    </footer>
  );
}

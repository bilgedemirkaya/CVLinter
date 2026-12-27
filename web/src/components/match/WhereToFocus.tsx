import type { JobMatch, MatchStatus } from "@/lib/api";

// The biggest gaps first: a must-have they lack beats one they're close to.
const FOCUS_ORDER: MatchStatus[] = ["missing", "close", "listed"];
const FOCUS_COUNT = 3;

export function WhereToFocus({ match }: { match: JobMatch }) {
  const focus = match.asks
    .filter((row) => row.required && row.next_step)
    .sort(
      (a, b) => FOCUS_ORDER.indexOf(a.status) - FOCUS_ORDER.indexOf(b.status),
    )
    .slice(0, FOCUS_COUNT);
  if (focus.length === 0) {
    return (
      <p className="mt-4 text-sm text-ink-soft">
        You have everything it requires. Go apply.
      </p>
    );
  }
  return (
    <div className="mt-5 rounded-md border border-line bg-base px-4 py-3">
      <p className="text-sm font-medium text-ink">What to work on</p>
      <ol className="mt-2 list-decimal space-y-1.5 pl-5 text-sm leading-relaxed text-ink-soft">
        {focus.map((row) => (
          <li key={row.ask}>
            <span className="text-ink">{row.ask}:</span> {row.next_step}
          </li>
        ))}
      </ol>
    </div>
  );
}

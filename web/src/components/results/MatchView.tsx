import type { JDMatchResult, MatchedRequirement } from "@/lib/api";
import { Eyebrow } from "@/components/Eyebrow";

/* The JD match "page": the honest gap analysis, rendered full-width with a
   way back to the report. Presentational — the match run and its state
   live in page.tsx so revisiting this view never re-spends a call. */

const STATUS_META: Record<
  MatchedRequirement["status"],
  { dot: string; label: string }
> = {
  evidenced: { dot: "bg-good", label: "evidenced" },
  mentioned: { dot: "bg-warn", label: "mentioned only" },
  missing: { dot: "bg-error", label: "missing" },
};

function RequirementRow({ row }: { row: MatchedRequirement }) {
  const meta = STATUS_META[row.status];
  const bullets = row.evidence.filter((e) => e.kind === "bullet");
  const claims = row.evidence.filter((e) => e.kind !== "bullet");

  return (
    <li className="border-t border-line py-3 first:border-t-0">
      <div className="flex items-start gap-2">
        <span
          className={`mt-[6px] h-2 w-2 shrink-0 rounded-full ${meta.dot}`}
        />
        <div className="min-w-0">
          <p className="text-sm text-ink">
            {row.requirement}{" "}
            <span className="font-mono text-xs tracking-[0.02em] text-ink-faint">
              {meta.label}
            </span>
          </p>
          {row.status === "mentioned" && (
            <p className="mt-0.5 text-xs leading-relaxed text-ink-faint">
              Listed in your {claims.map((e) => e.where).join(", ") || "skills"}
              , but no bullet shows you doing it. A recruiter can&apos;t verify
              it.
            </p>
          )}
          {row.status === "missing" && row.note && (
            <p className="mt-0.5 text-xs leading-relaxed text-ink-faint">
              {row.note}
            </p>
          )}
          {bullets.map((e) => (
            <p
              key={e.index}
              className="mt-1.5 border-l-2 border-line pl-3 text-xs leading-relaxed text-ink-soft"
            >
              {e.text}
              <span className="ml-1.5 font-mono text-ink-faint">
                · {e.where}
              </span>
            </p>
          ))}
        </div>
      </div>
    </li>
  );
}

export function MatchView({
  status,
  result,
  error,
  onBack,
  onRetry,
}: {
  status: "matching" | "done" | "error";
  result: JDMatchResult | null;
  error: string | null;
  onBack: () => void;
  onRetry: () => void;
}) {
  return (
    <div>
      <div className="mb-8">
        <button
          onClick={onBack}
          className="font-mono text-sm text-accent transition-colors duration-120 ease-out hover:text-accent-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          ← back to report
        </button>
      </div>

      <section className="rounded-lg border border-line bg-surface p-6">
        <Eyebrow>JD match</Eyebrow>

        {status === "matching" && (
          <p className="flex items-center gap-2 text-sm text-ink-soft">
            <span className="pulse-soft h-2 w-2 rounded-full bg-accent" />
            Reading the posting against your bullets. A few seconds.
          </p>
        )}

        {status === "error" && (
          <>
            <p className="rounded-md border border-error/40 bg-error/8 px-4 py-3 text-sm text-ink">
              {error}
            </p>
            <button
              onClick={onRetry}
              className="mt-3 rounded-md border border-line-strong px-4 py-2 font-mono text-sm font-medium text-ink transition-colors duration-120 ease-out hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            >
              try again
            </button>
          </>
        )}

        {status === "done" && result && (
          <>
            <p className="font-mono text-sm text-ink">
              You evidence{" "}
              <span className="tabular-nums">{result.evidenced}</span> of{" "}
              <span className="tabular-nums">{result.requirements.length}</span>{" "}
              requirements
              {result.mentioned > 0 && (
                <span className="text-ink-soft">
                  {" "}
                  · {result.mentioned} more{" "}
                  {result.mentioned === 1 ? "is" : "are"} mentioned but never
                  shown
                </span>
              )}
            </p>
            <ul className="mt-4">
              {result.requirements.map((row) => (
                <RequirementRow key={row.requirement} row={row} />
              ))}
            </ul>
            <p className="mt-4 text-xs leading-relaxed text-ink-faint">
              Anchored to this posting only. See the{" "}
              <a
                href="/methodology"
                className="text-accent hover:text-accent-hover"
              >
                methodology
              </a>
              . Missing doesn&apos;t mean add keywords. Claim it only if you
              have the work.
            </p>
          </>
        )}
      </section>
    </div>
  );
}

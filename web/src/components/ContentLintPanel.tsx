import type { Finding } from "@/lib/api";
import { Eyebrow } from "@/components/Eyebrow";
import { SEVERITY_DOT } from "@/components/SignalNote";

/* The content-lint tally: the ESLint model. Counts of concrete findings,
   grouped by rule — never a quality grade. */
const RULE_LABELS: Record<string, [string, string]> = {
  "weak-opener": [
    "bullet opens with a weak verb — responsibility, not impact",
    "bullets open with a weak verb — responsibility, not impact",
  ],
  "no-metric": [
    "role shows no measurable outcome",
    "roles show no measurable outcome",
  ],
  "long-bullet": ["bullet over 45 words", "bullets over 45 words"],
  "fragment-bullet": [
    "bullet reads as a fragment",
    "bullets read as fragments",
  ],
  "first-person": ["bullet uses first person", "bullets use first person"],
  "responsibility-phrasing": [
    "bullet describes responsibility, not impact",
    "bullets describe responsibility, not impact",
  ],
  "vague-claim": [
    "bullet makes a claim without evidence",
    "bullets make claims without evidence",
  ],
  "tense-inconsistent": [
    "bullet has inconsistent tense",
    "bullets have inconsistent tense",
  ],
};

export function ContentLintPanel({ findings }: { findings: Finding[] }) {
  const toFix = findings.filter((f) => f.severity === "warning").length;
  const toConsider = findings.filter((f) => f.severity === "info").length;

  const groups = new Map<string, Finding[]>();
  for (const f of findings) {
    const key = f.rule ?? f.message;
    groups.set(key, [...(groups.get(key) ?? []), f]);
  }

  return (
    <section className="mb-8 rounded-lg border border-line bg-surface p-6">
      <Eyebrow>Content lint</Eyebrow>
      {findings.length === 0 ? (
        <p className="font-mono text-sm text-ink-faint">nothing to flag.</p>
      ) : (
        <>
          <p className="font-mono text-sm text-ink">
            <span className="tabular-nums">{toFix}</span>{" "}
            {toFix === 1 ? "thing" : "things"} to fix,{" "}
            <span className="tabular-nums">{toConsider}</span> to consider
          </p>
          <ul className="mt-3 space-y-1.5">
            {[...groups.entries()].map(([key, group]) => {
              const labels = RULE_LABELS[key];
              const label = labels
                ? group.length === 1
                  ? labels[0]
                  : labels[1]
                : group[0].message;
              return (
                <li key={key} className="flex items-start gap-2 text-sm">
                  <span
                    className={`mt-[7px] h-2 w-2 shrink-0 rounded-full ${SEVERITY_DOT[group[0].severity]}`}
                  />
                  <span className="text-ink-soft">
                    {labels && (
                      <span className="font-mono tabular-nums text-ink">
                        {group.length}{" "}
                      </span>
                    )}
                    {label}
                  </span>
                </li>
              );
            })}
          </ul>
          <p className="mt-3 text-xs leading-relaxed text-ink-faint">
            Lint is a tally of specific findings, each shown at its bullet below
            — not a quality grade. We don&apos;t do those; see the{" "}
            <a
              href="/methodology"
              className="text-accent hover:text-accent-hover"
            >
              methodology
            </a>
            .
          </p>
        </>
      )}
    </section>
  );
}

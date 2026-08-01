"use client";

import type { Finding, ParseResponse } from "@/lib/api";
import { Eyebrow } from "@/components/Eyebrow";
import {
  FixPanel,
  FIX_QUESTIONS,
  type ApprovedFix,
} from "@/components/FixFlow";

/* The worklist, in the editor language the landing establishes (5b): each
   finding is the user's own line with the offending fragment squiggled in
   its severity color, and the diagnostic card sits under it with the rule
   id and the fix flow as its action row. Errors first, then warnings, then
   notes. Severity counts, never a grade. */

const SEVERITY_DOT: Record<Finding["severity"], string> = {
  error: "bg-error",
  warning: "bg-warn",
  info: "bg-info",
};

const SQUIGGLE: Record<Finding["severity"], string> = {
  error: "decoration-error",
  warning: "decoration-warn",
  info: "decoration-info",
};

const SEVERITY_TEXT: Record<Finding["severity"], string> = {
  error: "text-error",
  warning: "text-warn",
  info: "text-info",
};

const GROUPS: { severity: Finding["severity"]; label: string }[] = [
  { severity: "error", label: "errors" },
  { severity: "warning", label: "warnings" },
  { severity: "info", label: "notes" },
];

interface Located {
  where: string;
  /* the exact user text a fix would apply to, when resolvable */
  fixText?: string;
}

function locate(finding: Finding, result: ParseResponse): Located {
  const work = finding.field_path.match(/^work_experience\[(\d+)\]/);
  if (work) {
    const job = result.work_experience[Number(work[1])];
    const where = job?.employer || job?.title || `role ${Number(work[1]) + 1}`;
    if (finding.field_path.endsWith(".bullets")) {
      const bullet = job?.bullets.find(
        (b) => b.slice(0, 60) === finding.detected_value,
      );
      return { where, fixText: bullet };
    }
    return { where };
  }
  const edu = finding.field_path.match(/^education\[(\d+)\]/);
  if (edu) {
    const entry = result.education[Number(edu[1])];
    return { where: entry?.institution || `education ${Number(edu[1]) + 1}` };
  }
  const project = finding.field_path.match(/^projects\[(\d+)\]/);
  if (project) {
    const entry = result.projects[Number(project[1])];
    return { where: entry?.name || `project ${Number(project[1]) + 1}` };
  }
  if (finding.field_path === "summary") {
    return { where: "summary", fixText: result.summary ?? undefined };
  }
  if (finding.field_path.startsWith("skills")) return { where: "skills" };
  if (finding.field_path.startsWith("contact")) {
    return { where: finding.field_path.replace(".", " · ") };
  }
  if (finding.field_path === "document") return { where: "document" };
  return { where: finding.field_path };
}

/* Which part of the line gets the squiggle. Deterministic rules point at
   their fragment; judgment rules underline the whole line. */
function fragmentOf(finding: Finding, text: string): [string, string, string] {
  let target: string | undefined;
  if (finding.rule === "weak-opener") {
    target = finding.message.match(/opens with "([^"]+)"/)?.[1];
  } else if (finding.rule === "first-person") {
    target = /\b(I|my|My)\b/.exec(text)?.[1];
  } else if (finding.rule === "summary-buzzword") {
    target = finding.message.match(/"([^"]+)"/)?.[1];
  }
  if (target) {
    const at = text.toLowerCase().indexOf(target.toLowerCase());
    if (at >= 0) {
      return [
        text.slice(0, at),
        text.slice(at, at + target.length),
        text.slice(at + target.length),
      ];
    }
  }
  return ["", text, ""];
}

/* Skill misreads read best as "your word → parser's word". The squiggled
   line replaces the swap sentence; detail keeps whatever the message says
   beyond it, cleaned up to stand alone. */
function misread(
  finding: Finding,
): { raw: string; name: string; detail: string } | null {
  if (!finding.field_path.startsWith("skills[")) return null;
  const m = finding.message.match(/^"(.+)" was read as "(.+?)"/);
  if (!m) return null;
  const rest = finding.message
    .slice(m[0].length)
    .replace(/^[,;.\s]+/, "")
    .trim();
  const detail = rest ? rest[0].toUpperCase() + rest.slice(1) : "";
  return { raw: m[1], name: m[2], detail };
}

/* A stable identity for session-level ignore state; findings carry no id. */
export function findingKey(finding: Finding): string {
  return `${finding.rule ?? "parse"}|${finding.field_path}|${finding.detected_value}`;
}

function Row({
  finding,
  result,
  fixes,
  onApprove,
  onIgnore,
}: {
  finding: Finding;
  result: ParseResponse;
  fixes: ApprovedFix[];
  onApprove: (fix: ApprovedFix) => void;
  onIgnore: () => void;
}) {
  const { where, fixText } = locate(finding, result);
  const swap = misread(finding);
  const detail = swap ? swap.detail : finding.message;
  const fixable =
    finding.lane === "content" &&
    finding.rule !== null &&
    finding.rule in FIX_QUESTIONS &&
    fixText !== undefined;
  const squiggle = `underline decoration-wavy underline-offset-4 ${SQUIGGLE[finding.severity]}`;

  let line: React.ReactNode = null;
  if (swap) {
    line = (
      <p className="mt-1 font-mono text-sm leading-relaxed">
        <span className={`text-ink ${squiggle}`}>{swap.raw}</span>
        <span className="text-ink-faint"> read as </span>
        <span className={SEVERITY_TEXT[finding.severity]}>{swap.name}</span>
      </p>
    );
  } else if (fixText) {
    const [pre, frag, post] = fragmentOf(finding, fixText);
    line = (
      <p className="mt-1 font-mono text-sm leading-relaxed text-ink">
        {pre}
        <span className={squiggle}>{frag}</span>
        {post}
      </p>
    );
  }

  return (
    <li className="py-3">
      <div className="flex flex-wrap items-baseline gap-x-2">
        <span className="font-mono text-xs tracking-[0.02em] text-ink-faint">
          {where}
        </span>
        {finding.lane === "content" && (
          <span className="rounded-sm border border-line px-1 font-mono text-xs tracking-[0.02em] text-ink-faint">
            lint
          </span>
        )}
        <button
          onClick={onIgnore}
          title="Hide this finding. It stays under ignored, restorable."
          className="ml-auto font-mono text-xs tracking-[0.02em] text-ink-faint transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          ignore
        </button>
      </div>

      {line}

      <div className="mt-2 overflow-hidden rounded-md border border-line bg-elevated">
        <div className="px-4 py-3">
          {detail && (
            <p className="font-mono text-xs leading-relaxed text-ink-soft">
              {detail}{" "}
              <span className="whitespace-nowrap text-ink-faint">
                cvlinter({finding.rule ?? "parse"})
              </span>
            </p>
          )}
          <p
            className={`text-xs leading-relaxed text-ink-faint ${detail ? "mt-1" : ""}`}
          >
            {finding.why_it_matters}{" "}
            {!detail && (
              <span className="whitespace-nowrap font-mono">
                cvlinter({finding.rule ?? "parse"})
              </span>
            )}
          </p>
        </div>
        {fixable && (
          <FixPanel
            finding={finding}
            bullet={fixText as string}
            roleLabel={where}
            approved={fixes.some((f) => f.original === fixText)}
            onApprove={onApprove}
          />
        )}
      </div>
    </li>
  );
}

export function Worklist({
  result,
  fixes,
  ignored,
  onApprove,
  onToggleIgnore,
}: {
  result: ParseResponse;
  fixes: ApprovedFix[];
  ignored: Set<string>;
  onApprove: (fix: ApprovedFix) => void;
  onToggleIgnore: (key: string) => void;
}) {
  const total = result.findings.length;
  const active = result.findings.filter((f) => !ignored.has(findingKey(f)));
  const dismissed = result.findings.filter((f) => ignored.has(findingKey(f)));

  return (
    <section className="mb-8 rounded-lg border border-line bg-surface p-6">
      <div className="flex items-baseline justify-between gap-4">
        <Eyebrow>Findings</Eyebrow>
        <span className="font-mono text-xs tracking-[0.02em] text-ink-faint">
          <span className="tabular-nums">{total}</span>{" "}
          {total === 1 ? "finding" : "findings"}
          {fixes.length > 0 && (
            <span className="text-good">
              {" "}
              · <span className="tabular-nums">{fixes.length}</span> fixed
            </span>
          )}
          {dismissed.length > 0 && (
            <>
              {" "}
              · <span className="tabular-nums">{dismissed.length}</span> ignored
            </>
          )}
        </span>
      </div>

      {total === 0 ? (
        <p className="font-mono text-sm text-ink-faint">
          Nothing to flag. That&apos;s rare.
        </p>
      ) : (
        GROUPS.map(({ severity, label }) => {
          const items = active.filter((f) => f.severity === severity);
          if (items.length === 0) return null;
          return (
            <div key={severity} className="mt-5 first-of-type:mt-2">
              <div className="mb-1 flex items-center gap-2 font-mono text-xs uppercase tracking-[0.02em] text-ink-faint">
                <span
                  className={`h-2 w-2 rounded-full ${SEVERITY_DOT[severity]}`}
                />
                {label} · <span className="tabular-nums">{items.length}</span>
              </div>
              <ul className="divide-y divide-line">
                {items.map((finding, i) => (
                  <Row
                    key={`${severity}-${i}`}
                    finding={finding}
                    result={result}
                    fixes={fixes}
                    onApprove={onApprove}
                    onIgnore={() => onToggleIgnore(findingKey(finding))}
                  />
                ))}
              </ul>
            </div>
          );
        })
      )}

      {/* Dismissed parser noise: out of the way, never gone. The score is
          untouched either way; it measures the parse, not your patience. */}
      {dismissed.length > 0 && (
        <div className="mt-5">
          <div className="mb-1 flex items-center gap-2 font-mono text-xs uppercase tracking-[0.02em] text-ink-faint">
            <span className="h-2 w-2 rounded-full bg-line-strong" />
            ignored · <span className="tabular-nums">{dismissed.length}</span>
          </div>
          <ul className="divide-y divide-line">
            {dismissed.map((finding) => (
              <li
                key={findingKey(finding)}
                className="flex items-baseline justify-between gap-3 py-2"
              >
                <span className="truncate font-mono text-xs text-ink-faint">
                  {finding.message}
                </span>
                <button
                  onClick={() => onToggleIgnore(findingKey(finding))}
                  className="shrink-0 font-mono text-xs text-ink-faint transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  restore
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}

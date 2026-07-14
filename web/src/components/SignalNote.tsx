import type { Finding } from "@/lib/api";

/* Severity styling shared by every finding rendering:
   error (warm red)  — the parser got it factually wrong
   warning (amber)   — worth double-checking
   info (teal)       — a quiet note
   Per STYLING_GUIDE.md, error is the one place bold color is warranted. */
export const SEVERITY_DOT: Record<Finding["severity"], string> = {
  error: "bg-error",
  warning: "bg-warn",
  info: "bg-info",
};

export function SignalNote({ signal }: { signal: Finding }) {
  return (
    <div className="mt-1.5 flex gap-2">
      <span
        className={`mt-[7px] h-2 w-2 shrink-0 rounded-full ${SEVERITY_DOT[signal.severity]}`}
      />
      <div className="text-sm leading-snug">
        <p
          className={
            signal.severity === "error"
              ? "text-error"
              : signal.severity === "warning"
                ? "text-warn"
                : "text-ink-soft"
          }
        >
          {signal.lane === "content" && (
            <span className="mr-1.5 rounded-sm border border-line px-1 font-mono text-xs tracking-[0.02em] text-ink-faint">
              lint
            </span>
          )}
          {signal.message}
        </p>
        <p className="mt-0.5 text-xs leading-relaxed text-ink-faint">
          {signal.why_it_matters}
        </p>
      </div>
    </div>
  );
}

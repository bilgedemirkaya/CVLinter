"use client";

import { useEffect, useState } from "react";
import {
  ApiError,
  exportCV,
  matchJD,
  parseCV,
  type JDMatchResult,
  type ParseResponse,
} from "@/lib/api";
import { UploadZone } from "@/components/UploadZone";
import { ParserPreview } from "@/components/ParserPreview";
import { JDModal } from "@/components/JDModal";
import { MatchView } from "@/components/results/MatchView";
import { VerdictLine } from "@/components/results/VerdictLine";
import { HeroLint } from "@/components/HeroLint";
import { DemoLint } from "@/components/DemoLint";
import type { ApprovedFix } from "@/components/FixFlow";

type State =
  | { status: "idle" }
  | { status: "parsing"; filename: string }
  | { status: "error"; message: string }
  | { status: "done"; filename: string; result: ParseResponse };

/* The JD decision gate: made explicitly, before the report renders. */
type JdChoice = "pending" | "provided" | "skipped";

type MatchState =
  | { status: "idle" }
  | { status: "matching" }
  | { status: "error"; error: string }
  | { status: "done"; result: JDMatchResult };

const SHORTCUTS: [string, string][] = [
  ["u", "upload a CV"],
  ["r", "show / hide the raw response"],
  ["?", "toggle this panel"],
];

export default function Home() {
  const [state, setState] = useState<State>({ status: "idle" });
  const [showShortcuts, setShowShortcuts] = useState(false);
  const [fixes, setFixes] = useState<ApprovedFix[]>([]);
  const [exporting, setExporting] = useState(false);

  // The JD gate + match run. The match result lives here so switching
  // between the report and the match view never re-spends a call.
  const [jdChoice, setJdChoice] = useState<JdChoice>("pending");
  const [activeJd, setActiveJd] = useState("");
  const [match, setMatch] = useState<MatchState>({ status: "idle" });
  const [view, setView] = useState<"report" | "match">("report");
  const [jdModalFromReport, setJdModalFromReport] = useState(false);

  async function runMatch(jd: string, cv: ParseResponse) {
    setMatch({ status: "matching" });
    try {
      const result = await matchJD(jd, cv);
      setMatch({ status: "done", result });
    } catch (err) {
      setMatch({
        status: "error",
        error:
          err instanceof ApiError
            ? err.message
            : "The matcher isn't reachable. Try again in a moment.",
      });
    }
  }

  // The posting can be committed before or after the parse lands; whichever
  // comes second triggers the match exactly once.
  useEffect(() => {
    if (
      state.status === "done" &&
      jdChoice === "provided" &&
      match.status === "idle"
    ) {
      runMatch(activeJd, state.result);
    }
  }, [state, jdChoice, match.status, activeJd]);

  async function handleExport(result: ParseResponse) {
    setExporting(true);
    try {
      const blob = await exportCV(result, fixes);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "cvlinter-ats-safe.pdf";
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setState({
        status: "error",
        message:
          err instanceof ApiError
            ? err.message
            : "The export couldn't be generated. Try again.",
      });
    } finally {
      setExporting(false);
    }
  }

  useEffect(() => {
    function onKeyDown(e: KeyboardEvent) {
      const target = e.target as HTMLElement | null;
      if (
        e.metaKey ||
        e.ctrlKey ||
        e.altKey ||
        target?.tagName === "INPUT" ||
        target?.tagName === "TEXTAREA"
      ) {
        return;
      }
      if (e.key === "?") setShowShortcuts((v) => !v);
      if (e.key === "Escape") setShowShortcuts(false);
      if (e.key === "u")
        document.querySelector<HTMLElement>('[data-kbd="upload"]')?.click();
      if (e.key === "r")
        document.querySelector<HTMLElement>('[data-kbd="raw"]')?.click();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  async function handleFile(file: File) {
    setFixes([]);
    setJdChoice("pending");
    setActiveJd("");
    setMatch({ status: "idle" });
    setView("report");
    setJdModalFromReport(false);
    setState({ status: "parsing", filename: file.name });
    try {
      const result = await parseCV(file);
      setState({ status: "done", filename: file.name, result });
    } catch (err) {
      const message =
        err instanceof ApiError
          ? err.message
          : "The parser isn't reachable. If you're running locally, check that the API is up on port 8001.";
      setState({ status: "error", message });
    }
  }

  const done = state.status === "done";
  // The report waits for the JD decision — paste or skip, explicitly.
  const showReport = done && jdChoice !== "pending";
  const gateOpen =
    jdChoice === "pending" &&
    (state.status === "parsing" || state.status === "done");

  return (
    <main
      className={`mx-auto w-full flex-1 px-6 py-10 ${showReport ? "max-w-6xl" : "max-w-2xl"}`}
    >
      {!showReport && (
        <>
          <header className="mb-8">
            <HeroLint />
          </header>

          <div className="mb-8">
            <DemoLint />
          </div>

          <UploadZone
            onFile={handleFile}
            onReject={(message) => setState({ status: "error", message })}
            disabled={state.status === "parsing" || done}
          />
          <p className="mt-3 text-center font-mono text-xs tracking-[0.02em] text-ink-faint">
            Nothing is stored. Your CV is parsed in memory and discarded.
          </p>

          {state.status === "parsing" && (
            <div className="mt-8 flex items-center gap-3">
              <span className="pulse-soft h-2 w-2 rounded-full bg-accent" />
              <p className="text-sm text-ink-soft">
                Reading{" "}
                <span className="font-mono text-ink">{state.filename}</span> the
                way an ATS would. Usually under 30 seconds.
              </p>
            </div>
          )}

          {done && jdChoice === "pending" && (
            <div className="mt-8 flex items-center gap-3">
              <span className="h-2 w-2 rounded-full bg-good" />
              <p className="text-sm text-ink-soft">
                Your report is ready. Paste a posting above, or skip.
              </p>
            </div>
          )}

          {state.status === "error" && (
            <div className="mt-8 rounded-md border border-error/40 bg-error/8 px-4 py-3 text-sm text-ink">
              {state.message}
            </div>
          )}
        </>
      )}

      {gateOpen && (
        <JDModal
          subtitle={
            state.status === "parsing"
              ? "While your CV parses, paste the posting you're targeting. The match runs alongside your report."
              : "Your report is ready. Paste a posting for the match, or skip."
          }
          skipLabel="skip, straight to my report"
          onSubmit={(jd) => {
            setActiveJd(jd);
            setJdChoice("provided");
          }}
          onSkip={() => setJdChoice("skipped")}
        />
      )}

      {showReport && jdModalFromReport && (
        <JDModal
          subtitle="Paste the posting you're targeting. We show which requirements you evidence, mention, or miss."
          skipLabel="cancel"
          onSubmit={(jd) => {
            setActiveJd(jd);
            setJdChoice("provided");
            setJdModalFromReport(false);
            setView("match");
          }}
          onSkip={() => setJdModalFromReport(false)}
        />
      )}

      {showReport && view === "report" && (
        <>
          {/* Report header: context line, verdict, actions. One place for
              each fact — severity tallies live in the worklist, the file
              name appears once, and only real actions get button weight. */}
          <header className="mb-10">
            <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
              <p className="font-mono text-xs tracking-[0.02em] text-ink-faint">
                parsed <span className="text-ink-soft">{state.filename}</span>
              </p>
              <button
                onClick={() => {
                  setFixes([]);
                  setState({ status: "idle" });
                }}
                className="font-mono text-xs tracking-[0.02em] text-ink-faint transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                parse another CV
              </button>
            </div>

            <div className="mt-3">
              <VerdictLine
                signals={state.result.findings.filter(
                  (f) => f.lane === "parse",
                )}
              />
            </div>

            <div className="mt-5 flex flex-wrap items-center justify-between gap-4">
              <div className="flex flex-wrap items-center gap-3">
                <button
                  onClick={() => handleExport(state.result)}
                  disabled={exporting}
                  className="shrink-0 rounded-md border border-accent px-4 py-2 font-mono text-sm font-medium text-accent transition-colors duration-120 ease-out hover:bg-accent/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base disabled:pointer-events-none disabled:opacity-50"
                >
                  {exporting
                    ? "rendering…"
                    : fixes.length > 0
                      ? `ATS-safe PDF (${fixes.length} ${fixes.length === 1 ? "fix" : "fixes"})`
                      : "ATS-safe PDF"}
                </button>
                <button
                  onClick={() =>
                    jdChoice === "provided"
                      ? setView("match")
                      : setJdModalFromReport(true)
                  }
                  className="shrink-0 rounded-md border border-line-strong px-4 py-2 font-mono text-sm font-medium text-ink transition-colors duration-120 ease-out hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base"
                >
                  {jdChoice === "provided"
                    ? "see JD match analysis →"
                    : "match against a JD"}
                </button>
              </div>
              <nav className="hidden gap-4 font-mono text-xs tracking-[0.02em] text-ink-faint md:flex">
                <a className="hover:text-ink-soft" href="#score">
                  score
                </a>
                <a className="hover:text-ink-soft" href="#findings">
                  findings
                </a>
                <a className="hover:text-ink-soft" href="#extraction">
                  extraction
                </a>
              </nav>
            </div>
          </header>
          <ParserPreview
            result={state.result}
            fixes={fixes}
            onApprove={(fix) => setFixes((prev) => [...prev, fix])}
          />
        </>
      )}

      {showReport && view === "match" && match.status !== "idle" && (
        <MatchView
          status={match.status}
          result={match.status === "done" ? match.result : null}
          error={match.status === "error" ? match.error : null}
          onBack={() => setView("report")}
          onRetry={() => runMatch(activeJd, state.result)}
        />
      )}

      {/* Keyboard shortcuts: a keycap in the corner instead of a row in the
          flow — the landing page has to fit a laptop screen unscrolled. */}
      <button
        onClick={() => setShowShortcuts((v) => !v)}
        aria-label="Keyboard shortcuts"
        title="keyboard shortcuts (?)"
        className="fixed bottom-3 right-3 z-30 rounded-sm border border-line bg-surface px-1.5 py-0.5 font-mono text-xs text-ink-faint transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
      >
        ?
      </button>

      {showShortcuts && (
        <div className="fixed bottom-10 right-3 rounded-lg border border-line bg-surface p-4">
          <p className="mb-2 font-mono text-xs uppercase tracking-[0.02em] text-ink-faint">
            Shortcuts
          </p>
          <ul className="space-y-1">
            {SHORTCUTS.map(([key, action]) => (
              <li key={key} className="flex gap-3 font-mono text-sm">
                <kbd className="w-4 text-center text-accent">{key}</kbd>
                <span className="text-ink-soft">{action}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </main>
  );
}

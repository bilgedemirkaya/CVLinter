"use client";

import { useEffect, useState } from "react";
import {
  ApiError,
  exportCV,
  matchJD,
  parseCV,
  type ApprovedFix,
  type JDMatchResult,
  type ParseResponse,
} from "@/lib/api";
import { UploadZone } from "@/components/UploadZone";
import { ScoreCard } from "@/components/ScoreCard";
import { JDModal } from "@/components/JDModal";
import { ExportPreview } from "@/components/results/ExportPreview";
import { MatchView } from "@/components/results/MatchView";
import { VerdictLine } from "@/components/results/VerdictLine";
import { HeroLint } from "@/components/HeroLint";
import { DemoLint } from "@/components/DemoLint";
import sampleReport from "@/data/sample-report.json";

type State =
  | { status: "idle" }
  | { status: "parsing"; filename: string }
  | { status: "error"; message: string }
  | { status: "done"; filename: string; result: ParseResponse };

/* Whether a posting has been committed for this CV yet. */
type JdChoice = "pending" | "provided";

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
  // Section order chosen via the preview's move controls; empty = the
  // template's classic order. Applies to the preview and the download.
  const [sectionOrder, setSectionOrder] = useState<string[]>([]);
  // Findings the user dismissed (parser noise they can't act on). Session
  // only, restorable; hides the row and leaves the score untouched.
  const [ignored, setIgnored] = useState<Set<string>>(new Set());
  const [exporting, setExporting] = useState(false);

  function toggleIgnored(key: string) {
    setIgnored((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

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

  // One entry per original line: approving or inline-editing a line that
  // already has a fix replaces it instead of stacking a second one.
  function addFix(fix: ApprovedFix) {
    setFixes((prev) => [
      ...prev.filter((f) => f.original !== fix.original),
      fix,
    ]);
  }

  async function handleExport(result: ParseResponse) {
    setExporting(true);
    try {
      const blob = await exportCV(result, fixes, sectionOrder);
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

  function resetReportState() {
    setFixes([]);
    setSectionOrder([]);
    setIgnored(new Set());
    setActiveJd("");
    setMatch({ status: "idle" });
    setView("report");
    setJdModalFromReport(false);
  }

  async function handleFile(file: File) {
    resetReportState();
    setJdChoice("pending");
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

  // The sample report: a fictional engineer's CV, analyzed by the real
  // pipeline at build time. No upload, no JD gate, instant.
  function showSample() {
    resetReportState();
    setJdChoice("pending");
    setState({
      status: "done",
      filename: "sample-cv.pdf",
      result: sampleReport as unknown as ParseResponse,
    });
  }

  const done = state.status === "done";
  // The report shows as soon as the parse lands. The JD step is opt-in from
  // the report header, not a gate in front of it.
  const showReport = done;

  return (
    <main
      className={`mx-auto w-full flex-1 px-6 py-10 ${showReport ? "max-w-5xl" : "max-w-2xl"}`}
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
          <p className="mt-2 text-center">
            <button
              onClick={showSample}
              disabled={state.status === "parsing"}
              className="font-mono text-xs tracking-[0.02em] text-accent transition-colors duration-120 ease-out hover:text-accent-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:pointer-events-none disabled:opacity-50"
            >
              no CV handy? see a sample report →
            </button>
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

          {state.status === "error" && (
            <div className="mt-8 rounded-md border border-error/40 bg-error/8 px-4 py-3 text-sm text-ink">
              {state.message}
            </div>
          )}
        </>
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
            <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
              <p className="font-mono text-xs tracking-[0.02em] text-ink-faint">
                parsed <span className="text-ink-soft">{state.filename}</span>
              </p>
              <div className="flex items-center gap-4">
                <button
                  onClick={() =>
                    jdChoice === "provided"
                      ? setView("match")
                      : setJdModalFromReport(true)
                  }
                  className="shrink-0 rounded-md border border-line-strong px-3 py-1.5 font-mono text-xs font-medium text-ink transition-colors duration-120 ease-out hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base"
                >
                  Job Description Match{jdChoice === "provided" ? " →" : ""}
                </button>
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
            </div>

            <div className="mt-3">
              <VerdictLine
                signals={state.result.findings.filter(
                  (f) => f.lane === "parse",
                )}
              />
              {/* Live progress: wording fixes land in the download, so the
                  tally moves as they're approved (the parse score measures
                  the uploaded file and doesn't). */}
              <p className="mt-1 font-mono text-xs tracking-[0.02em] text-ink-faint">
                <span className="tabular-nums">
                  {state.result.findings.length}
                </span>{" "}
                findings
                {fixes.length > 0 && (
                  <span className="text-good">
                    {" "}
                    · <span className="tabular-nums">{fixes.length}</span> fixed
                    in your download
                  </span>
                )}
              </p>
            </div>
          </header>
          {state.result.score && (
            <div id="score" className="scroll-mt-6">
              <ScoreCard score={state.result.score} />
            </div>
          )}
          <ExportPreview
            result={state.result}
            fixes={fixes}
            sectionOrder={sectionOrder}
            ignored={ignored}
            exporting={exporting}
            onDownload={() => handleExport(state.result)}
            onRevert={(fix) =>
              setFixes((prev) => prev.filter((f) => f !== fix))
            }
            onToggleIgnore={toggleIgnored}
            onEdit={addFix}
            onReorder={setSectionOrder}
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

"use client";

import { useEffect, useRef, useState } from "react";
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
import { ExportPreview } from "@/components/results/ExportPreview";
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

const DEFAULT_PREVIEW_PX = 440;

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

  // The editor split: a draggable divider between analysis and preview,
  // either side collapsible to a slim rail. Desktop only; small screens
  // stack the panes.
  const [previewPx, setPreviewPx] = useState(DEFAULT_PREVIEW_PX);
  const [pane, setPane] = useState<"split" | "analysis" | "preview">("split");
  const [dragging, setDragging] = useState(false);
  const splitRef = useRef<HTMLDivElement>(null);

  function onDividerPointerDown(e: React.PointerEvent<HTMLDivElement>) {
    e.preventDefault();
    e.currentTarget.setPointerCapture(e.pointerId);
    setDragging(true);
  }

  function onDividerPointerMove(e: React.PointerEvent<HTMLDivElement>) {
    if (!dragging || !splitRef.current) return;
    const rect = splitRef.current.getBoundingClientRect();
    const width = Math.round(rect.right - e.clientX);
    const widest = Math.max(320, Math.round(rect.width) - 420);
    setPreviewPx(Math.min(Math.max(width, 320), widest));
  }

  function onDividerPointerUp(e: React.PointerEvent<HTMLDivElement>) {
    e.currentTarget.releasePointerCapture(e.pointerId);
    setDragging(false);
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

  async function handleFile(file: File) {
    setFixes([]);
    setSectionOrder([]);
    setIgnored(new Set());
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
      className={`mx-auto w-full flex-1 px-6 py-10 ${showReport ? "max-w-7xl" : "max-w-2xl"}`}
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

            <div className="mt-5 flex flex-wrap items-center justify-between gap-4">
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
          {/* The editor split: analysis left, the live export preview
              right, a draggable divider between them; either side collapses
              to a slim rail. Stacks on small screens. */}
          <div
            ref={splitRef}
            className={`lg:flex lg:items-start ${dragging ? "cursor-col-resize select-none" : ""}`}
          >
            {pane === "preview" && (
              <button
                onClick={() => setPane("split")}
                title="show the analysis"
                aria-label="Show the analysis"
                className="sticky top-6 mr-3 hidden h-[calc(100vh-3rem)] w-6 shrink-0 items-center justify-center rounded-md border border-line bg-surface font-mono text-xs text-ink-faint transition-colors duration-120 ease-out hover:text-ink lg:flex"
              >
                ›
              </button>
            )}

            <div
              className={`min-w-0 lg:flex-1 ${pane === "preview" ? "lg:hidden" : ""}`}
            >
              <ParserPreview
                result={state.result}
                fixes={fixes}
                ignored={ignored}
                onApprove={addFix}
                onToggleIgnore={toggleIgnored}
              />
            </div>

            {pane === "split" && (
              <div
                role="separator"
                aria-orientation="vertical"
                aria-label="Resize the preview"
                onPointerDown={onDividerPointerDown}
                onPointerMove={onDividerPointerMove}
                onPointerUp={onDividerPointerUp}
                onDoubleClick={() => setPreviewPx(DEFAULT_PREVIEW_PX)}
                className="group sticky top-6 mx-1.5 hidden h-[calc(100vh-3rem)] w-4 shrink-0 cursor-col-resize flex-col items-center justify-center gap-2 lg:flex"
              >
                <button
                  onPointerDown={(e) => e.stopPropagation()}
                  onClick={() => setPane("preview")}
                  title="hide the analysis"
                  aria-label="Hide the analysis"
                  className="rounded-sm border border-line bg-surface px-1 font-mono text-xs text-ink-faint transition-colors duration-120 ease-out hover:text-ink"
                >
                  ‹
                </button>
                <div className="h-16 w-[3px] rounded-full bg-line transition-colors duration-120 ease-out group-hover:bg-line-strong" />
                <button
                  onPointerDown={(e) => e.stopPropagation()}
                  onClick={() => setPane("analysis")}
                  title="hide the preview"
                  aria-label="Hide the preview"
                  className="rounded-sm border border-line bg-surface px-1 font-mono text-xs text-ink-faint transition-colors duration-120 ease-out hover:text-ink"
                >
                  ›
                </button>
              </div>
            )}

            <div
              style={{ "--preview-w": `${previewPx}px` } as React.CSSProperties}
              className={`min-w-0 ${
                pane === "analysis"
                  ? "lg:hidden"
                  : pane === "preview"
                    ? "lg:flex-1"
                    : "lg:w-[var(--preview-w)] lg:shrink-0"
              }`}
            >
              <ExportPreview
                result={state.result}
                fixes={fixes}
                sectionOrder={sectionOrder}
                exporting={exporting}
                onDownload={() => handleExport(state.result)}
                onRevert={(fix) =>
                  setFixes((prev) => prev.filter((f) => f !== fix))
                }
                onEdit={addFix}
                onReorder={setSectionOrder}
              />
            </div>

            {pane === "analysis" && (
              <button
                onClick={() => setPane("split")}
                title="show the preview"
                aria-label="Show the preview"
                className="sticky top-6 ml-3 hidden h-[calc(100vh-3rem)] w-6 shrink-0 items-center justify-center rounded-md border border-line bg-surface font-mono text-xs text-ink-faint transition-colors duration-120 ease-out hover:text-ink lg:flex"
              >
                ‹
              </button>
            )}
          </div>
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

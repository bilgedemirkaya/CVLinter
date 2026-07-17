"use client";

import { useEffect, useState } from "react";
import { ApiError, exportCV, parseCV, type ParseResponse } from "@/lib/api";
import { UploadZone } from "@/components/UploadZone";
import { ParserPreview } from "@/components/ParserPreview";
import { JDMatchPanel } from "@/components/JDMatchPanel";
import type { ApprovedFix } from "@/components/FixFlow";

type State =
  | { status: "idle" }
  | { status: "parsing"; filename: string }
  | { status: "error"; message: string }
  | { status: "done"; filename: string; result: ParseResponse };

function fileBadge(filename: string) {
  const ext = filename.slice(filename.lastIndexOf(".") + 1).toUpperCase();
  return (
    <span className="ml-2 rounded-sm border border-line px-1.5 py-0.5 font-mono text-xs tracking-[0.02em] text-ink-faint">
      {ext}
    </span>
  );
}

const SHORTCUTS: [string, string][] = [
  ["u", "upload a CV"],
  ["r", "show / hide the raw response"],
  ["?", "toggle this panel"],
];

/* What a first-time visitor gets, before we ask for a file. Mono eyebrows,
   short sans sentences — the site's promise in three lines. */
const WHAT_YOU_GET: [string, string][] = [
  [
    "parse preview",
    "Your CV side-by-side with what the parser extracted — every field, every mis-read flagged and explained.",
  ],
  [
    "transparent score",
    "How well your formatting survives an ATS. Every lost point itemized; the method is public.",
  ],
  [
    "lint + jd match",
    "Code-review-style findings on your bullets, and an honest gap analysis against any job posting. Never a fake grade.",
  ],
];

export default function Home() {
  const [state, setState] = useState<State>({ status: "idle" });
  const [showShortcuts, setShowShortcuts] = useState(false);
  const [fixes, setFixes] = useState<ApprovedFix[]>([]);
  const [exporting, setExporting] = useState(false);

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
            : "The export couldn't be generated — try again.",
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

  return (
    <main
      className={`mx-auto w-full flex-1 px-6 ${done ? "max-w-6xl py-10" : "max-w-2xl py-16"}`}
    >
      {!done && (
        <>
          <header className="mb-10">
            <h1 className="text-2xl font-semibold leading-snug tracking-tight">
              See your CV the way an ATS sees it.
            </h1>
            <p className="mt-3 leading-relaxed text-ink-soft">
              Recruiters rarely read your CV first — a parser does. Upload yours
              to watch a real applicant-tracking parser read it, and find out
              what survives.
            </p>
          </header>

          <UploadZone
            onFile={handleFile}
            onReject={(message) => setState({ status: "error", message })}
            disabled={state.status === "parsing"}
          />
          <p className="mt-3 text-center font-mono text-xs tracking-[0.02em] text-ink-faint">
            Nothing is stored — your CV is parsed in memory and discarded.
          </p>

          {state.status === "parsing" && (
            <div className="mt-8 flex items-center gap-3">
              <span className="pulse-soft h-2 w-2 rounded-full bg-accent" />
              <p className="text-sm text-ink-soft">
                Reading{" "}
                <span className="font-mono text-ink">{state.filename}</span> the
                way an ATS would — usually 15–30 seconds.
              </p>
            </div>
          )}

          {state.status === "error" && (
            <div className="mt-8 rounded-md border border-error/40 bg-error/8 px-4 py-3 text-sm text-ink">
              {state.message}
            </div>
          )}

          {state.status === "idle" && (
            <div className="mt-14 grid gap-8 border-t border-line pt-10 sm:grid-cols-3">
              {WHAT_YOU_GET.map(([label, text]) => (
                <div key={label}>
                  <h2 className="mb-2 font-mono text-xs uppercase tracking-[0.02em] text-ink-faint">
                    {label}
                  </h2>
                  <p className="text-sm leading-relaxed text-ink-soft">
                    {text}
                  </p>
                </div>
              ))}
            </div>
          )}
        </>
      )}

      {state.status === "done" && (
        <>
          <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
            <p className="text-sm text-ink-faint">
              Parsed{" "}
              <span className="font-mono text-ink-soft">{state.filename}</span>
              {fileBadge(state.filename)}
            </p>
            <div className="flex items-center gap-4">
              <nav className="hidden gap-4 font-mono text-xs tracking-[0.02em] text-ink-faint md:flex">
                <a className="hover:text-ink-soft" href="#score">
                  score
                </a>
                <a className="hover:text-ink-soft" href="#lint">
                  lint
                </a>
                <a className="hover:text-ink-soft" href="#extraction">
                  extraction
                </a>
                <a className="hover:text-ink-soft" href="#jd-match">
                  jd match
                </a>
              </nav>
              <button
                onClick={() => handleExport(state.result)}
                disabled={exporting}
                className="shrink-0 rounded-md border border-line-strong px-4 py-2 font-mono text-sm font-medium text-ink transition-colors duration-120 ease-out hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base disabled:pointer-events-none disabled:opacity-50"
              >
                {exporting
                  ? "rendering…"
                  : fixes.length > 0
                    ? `ATS-safe PDF (${fixes.length} ${fixes.length === 1 ? "fix" : "fixes"})`
                    : "ATS-safe PDF"}
              </button>
              <button
                onClick={() => {
                  setFixes([]);
                  setState({ status: "idle" });
                }}
                className="shrink-0 rounded-md border border-line-strong px-4 py-2 font-mono text-sm font-medium text-ink transition-colors duration-120 ease-out hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base"
              >
                parse another CV
              </button>
            </div>
          </div>
          <ParserPreview
            result={state.result}
            fixes={fixes}
            onApprove={(fix) => setFixes((prev) => [...prev, fix])}
          />
          <div id="jd-match">
            <JDMatchPanel cv={state.result} />
          </div>
        </>
      )}

      <div className="mt-16 flex justify-end">
        <button
          onClick={() => setShowShortcuts((v) => !v)}
          className="font-mono text-xs tracking-[0.02em] text-ink-faint transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          press ? for shortcuts
        </button>
      </div>

      {showShortcuts && (
        <div className="fixed bottom-6 right-6 rounded-lg border border-line bg-surface p-4">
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

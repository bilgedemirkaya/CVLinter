"use client";

import { useEffect, useState } from "react";
import { ApiError, parseCV, type ParseResponse } from "@/lib/api";
import { UploadZone } from "@/components/UploadZone";
import { ParserPreview } from "@/components/ParserPreview";
import { JDMatchPanel } from "@/components/JDMatchPanel";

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

export default function Home() {
  const [state, setState] = useState<State>({ status: "idle" });
  const [showShortcuts, setShowShortcuts] = useState(false);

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
      className={`mx-auto flex min-h-screen flex-col px-6 py-16 ${done ? "max-w-6xl" : "max-w-2xl"}`}
    >
      <header className="mb-12 flex items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Cvlinter</h1>
          <p className="mt-2 text-ink-soft">
            See exactly what an ATS extracts from your CV.
          </p>
        </div>
        {done && (
          <button
            onClick={() => setState({ status: "idle" })}
            className="shrink-0 rounded-md border border-line-strong px-4 py-2 font-mono text-sm font-medium text-ink transition-colors duration-120 ease-out hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base"
          >
            parse another CV
          </button>
        )}
      </header>

      {!done && (
        <>
          <UploadZone
            onFile={handleFile}
            onReject={(message) => setState({ status: "error", message })}
            disabled={state.status === "parsing"}
          />
          <p className="mt-3 text-center font-mono text-xs tracking-[0.02em] text-ink-faint">
            Nothing is stored — your CV is parsed in memory and discarded.
          </p>
        </>
      )}

      {state.status === "parsing" && (
        <div className="mt-8 flex items-center gap-3">
          <span className="pulse-soft h-2 w-2 rounded-full bg-accent" />
          <p className="text-sm text-ink-soft">
            Reading <span className="font-mono text-ink">{state.filename}</span>{" "}
            the way an ATS would — usually 15–30 seconds.
          </p>
        </div>
      )}

      {state.status === "error" && (
        <div className="mt-8 rounded-md border border-error/40 bg-error/8 px-4 py-3 text-sm text-ink">
          {state.message}
        </div>
      )}

      {state.status === "done" && (
        <>
          <p className="mb-6 text-sm text-ink-faint">
            Parsed{" "}
            <span className="font-mono text-ink-soft">{state.filename}</span>
            {fileBadge(state.filename)}
          </p>
          <ParserPreview result={state.result} />
          <JDMatchPanel cv={state.result} />
        </>
      )}

      <footer className="mt-16 flex justify-end">
        <button
          onClick={() => setShowShortcuts((v) => !v)}
          className="font-mono text-xs tracking-[0.02em] text-ink-faint transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
        >
          press ? for shortcuts
        </button>
      </footer>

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

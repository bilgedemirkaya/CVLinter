"use client";

import { useState } from "react";
import { ApiError, parseCV, type ParseResponse } from "@/lib/api";
import { UploadZone } from "@/components/UploadZone";

type State =
  | { status: "idle" }
  | { status: "parsing"; filename: string }
  | { status: "error"; message: string }
  | { status: "done"; filename: string; result: ParseResponse };

export default function Home() {
  const [state, setState] = useState<State>({ status: "idle" });

  async function handleFile(file: File) {
    setState({ status: "parsing", filename: file.name });
    try {
      const result = await parseCV(file);
      setState({ status: "done", filename: file.name, result });
    } catch (err) {
      const message =
        err instanceof ApiError
          ? err.message
          : "Could not reach the parser. Is the API running on port 8000?";
      setState({ status: "error", message });
    }
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-2xl flex-col px-6 py-16">
      <header className="mb-10">
        <h1 className="text-2xl font-semibold tracking-tight">Cvlinter</h1>
        <p className="mt-2 text-neutral-400">
          See exactly what an ATS extracts from your CV.
        </p>
      </header>

      <UploadZone
        onFile={handleFile}
        onReject={(message) => setState({ status: "error", message })}
        disabled={state.status === "parsing"}
      />

      {state.status === "parsing" && (
        <div className="mt-6 flex items-center gap-3 text-sm text-neutral-400">
          <span className="h-4 w-4 animate-spin rounded-full border-2 border-neutral-700 border-t-indigo-500" />
          <span>
            Parsing <span className="font-mono">{state.filename}</span> — the
            same way an ATS does. Takes ~15–30s.
          </span>
        </div>
      )}

      {state.status === "error" && (
        <div className="mt-6 rounded-md border border-red-900 bg-red-950/40 px-4 py-3 text-sm text-red-300">
          {state.message}
        </div>
      )}

      {state.status === "done" && (
        <section className="mt-6 rounded-md border border-neutral-800 px-4 py-3 text-sm">
          <p className="text-neutral-300">
            Parsed <span className="font-mono">{state.filename}</span>
          </p>
          {/* Placeholder until the parser preview (next step) lands. */}
          <dl className="mt-3 grid grid-cols-2 gap-x-6 gap-y-1 font-mono text-xs text-neutral-500 sm:grid-cols-4">
            <div>
              <dt className="inline">name: </dt>
              <dd className="inline text-neutral-300">
                {state.result.contact.name ?? "—"}
              </dd>
            </div>
            <div>
              <dt className="inline">jobs: </dt>
              <dd className="inline text-neutral-300">
                {state.result.work_experience.length}
              </dd>
            </div>
            <div>
              <dt className="inline">education: </dt>
              <dd className="inline text-neutral-300">
                {state.result.education.length}
              </dd>
            </div>
            <div>
              <dt className="inline">skills: </dt>
              <dd className="inline text-neutral-300">
                {state.result.skills_flat.length}
              </dd>
            </div>
          </dl>
        </section>
      )}
    </main>
  );
}

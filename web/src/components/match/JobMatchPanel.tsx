"use client";

import { useState } from "react";
import {
  ApiError,
  matchJob,
  type JobMatch,
  type ParseResponse,
} from "@/lib/api";
import { useReportEdits } from "@/components/report/ReportEdits";
import {
  eyebrow,
  outlineButton,
  quietAction,
  smallOutlineButton,
  textAction,
} from "@/components/ui/styles";
import { AskList } from "./AskList";
import { MatchFacts } from "./MatchFacts";
import { PeopleToContact } from "./PeopleToContact";
import { ReadinessBar } from "./ReadinessBar";
import { Tailoring } from "./Tailoring";

/* Paste a job post, see how the CV fits it: a readiness score, the facts of
   the post, what it asks for row by row (gaps first, each with its next
   step), ways to aim the CV at it, and who to write to. */
export function JobMatchPanel({
  result,
  onClose,
}: {
  result: ParseResponse;
  onClose: () => void;
}) {
  const { fixes } = useReportEdits();
  const [jdText, setJdText] = useState("");
  const [match, setMatch] = useState<JobMatch | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // the edits the current match was made with, to know when it's out of
  // date, and the score before the last re-check
  const [matchedFixes, setMatchedFixes] = useState("");
  const [previous, setPrevious] = useState<number | null>(null);
  const fixesKey = JSON.stringify(fixes);

  async function compare() {
    setLoading(true);
    setError(null);
    try {
      const next = await matchJob(result, jdText, fixes);
      setPrevious(match ? match.readiness.score : null);
      setMatch(next);
      setMatchedFixes(fixesKey);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "The match didn't finish. Try again.",
      );
    } finally {
      setLoading(false);
    }
  }

  function startAgain() {
    setMatch(null);
    setPrevious(null);
  }

  return (
    <section className="rounded-lg border border-line bg-surface p-6">
      {/* closing lives here, so opening the panel never changes the CV
          toolbar */}
      <div className="mb-4 flex items-center justify-between">
        <p className={eyebrow}>Match a role</p>
        <button type="button" onClick={onClose} className={quietAction}>
          close
        </button>
      </div>
      {match ? (
        <>
          {fixesKey !== matchedFixes && (
            <div className="mb-5 flex flex-wrap items-center gap-3 rounded-md border border-accent/40 bg-accent/5 px-4 py-2.5 text-sm text-ink">
              <span>Your CV changed.</span>
              <button
                type="button"
                onClick={compare}
                disabled={loading}
                className={smallOutlineButton}
              >
                {loading ? "calculating…" : "calculate again with my changes"}
              </button>
            </div>
          )}
          <ReadinessBar readiness={match.readiness} previous={previous} />
          <MatchFacts match={match} />
          <AskList asks={match.asks} />
          <Tailoring steps={match.tailoring} />
          <PeopleToContact job={match.job} />
          <button
            type="button"
            onClick={startAgain}
            className={`mt-6 ${textAction}`}
          >
            try another job post
          </button>
        </>
      ) : (
        <>
          <label
            htmlFor="job-post"
            className="mb-4 block text-sm text-ink-soft"
          >
            Paste a job post to see how you fit.
          </label>
          <textarea
            id="job-post"
            value={jdText}
            onChange={(e) => setJdText(e.target.value)}
            rows={8}
            placeholder="Paste the job post"
            className="w-full rounded-md border border-line bg-base px-3 py-2 text-sm text-ink placeholder:text-ink-faint focus:border-accent focus:outline-none"
          />
          <div className="mt-3 flex items-center gap-4">
            <button
              type="button"
              onClick={compare}
              disabled={loading || jdText.trim().length === 0}
              className={outlineButton}
            >
              {loading ? "comparing…" : "compare"}
            </button>
            {loading && (
              <span className="text-sm text-ink-soft">About 20 seconds.</span>
            )}
          </div>
        </>
      )}

      {error && <p className="mt-3 text-sm text-error">{error}</p>}
    </section>
  );
}

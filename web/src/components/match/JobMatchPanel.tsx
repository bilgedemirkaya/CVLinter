"use client";

import { useState } from "react";
import {
  ApiError,
  matchJob,
  type JobMatch,
  type ParseResponse,
  type Profile,
  type SampleMatch,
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
import { InterviewPrep } from "./InterviewPrep";
import { MatchFacts } from "./MatchFacts";
import { MatchSummary } from "./MatchSummary";
import { Tailoring } from "./Tailoring";

/* Paste a job post, see how the CV fits it: how many of its asks the CV
   shows, the facts of the post, what it asks for row by row (gaps first,
   each with its next step), and ways to aim the CV at it. */
export function JobMatchPanel({
  result,
  profile,
  onClose,
  sample,
}: {
  result: ParseResponse;
  profile: Profile;
  onClose: () => void;
  sample?: SampleMatch;
}) {
  const { fixes } = useReportEdits();
  const [jdText, setJdText] = useState(sample?.jd_text ?? "");
  const [match, setMatch] = useState<JobMatch | null>(sample?.match ?? null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // the edits the current match was made with, to know when it's out of
  // date, and the score before the last re-check
  const [matchedFixes, setMatchedFixes] = useState(() =>
    sample ? JSON.stringify(fixes) : "",
  );
  const [previous, setPrevious] = useState<JobMatch | null>(null);
  const fixesKey = JSON.stringify(fixes);

  async function compare() {
    setLoading(true);
    setError(null);
    try {
      const next = await matchJob(result, jdText, fixes, profile);
      setPrevious(match);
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
          <MatchSummary match={match} previous={previous} />
          {match.field_change && (
            <p className="mt-3 text-sm text-ink-soft">
              <span className="font-medium text-ink">A field change:</span>{" "}
              {match.field_change.from_field} to {match.field_change.to_field}.
              The next steps aim at a track record in the new field.
            </p>
          )}
          <MatchFacts match={match} />
          <AskList asks={match.asks} findings={result.findings} />
          <Tailoring steps={match.tailoring} />
          {/* keyed by the match, so a re-check drops the old questions */}
          <InterviewPrep
            initial={
              sample && match === sample.match ? sample.questions : undefined
            }
            key={match.method_version + match.readiness + match.asks.length}
            result={result}
            jdText={jdText}
            match={match}
            profile={profile}
          />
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

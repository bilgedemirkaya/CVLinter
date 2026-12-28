"use client";

import { useState } from "react";
import {
  ApiError,
  interviewQuestions,
  type InterviewQuestion,
  type JobMatch,
  type ParseResponse,
  type Profile,
} from "@/lib/api";
import { useReportEdits } from "@/components/report/ReportEdits";
import {
  eyebrow,
  inlineAction,
  smallOutlineButton,
} from "@/components/ui/styles";
import { COFFEE_URL } from "@/lib/links";
import { clip } from "./clip";

/* Questions an interviewer for this job would likely ask this person: about
   the lines the job cares about, and scenarios for the gaps. Each says what
   the interviewer is checking. No answers: they prepare their own. */
export function InterviewPrep({
  result,
  jdText,
  match,
  profile,
  initial,
}: {
  result: ParseResponse;
  jdText: string;
  match: JobMatch;
  profile: Profile;
  // the sample report's saved questions, shown without a call
  initial?: InterviewQuestion[];
}) {
  const { fixes } = useReportEdits();
  const [questions, setQuestions] = useState<InterviewQuestion[] | null>(
    initial ?? null,
  );
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const got = await interviewQuestions(
        result,
        jdText,
        match,
        fixes,
        profile,
      );
      setQuestions(got.questions);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "The questions didn't finish. Try again.",
      );
    } finally {
      setLoading(false);
    }
  }

  const digIn = questions?.filter((q) => q.kind === "dig-in") ?? [];
  const scenarios = questions?.filter((q) => q.kind === "scenario") ?? [];

  return (
    <div className="mt-6">
      <p className={eyebrow}>Interview prep</p>
      {questions === null ? (
        <div className="mt-2 flex items-center gap-4">
          <button
            type="button"
            onClick={load}
            disabled={loading}
            className={smallOutlineButton}
          >
            {loading ? "thinking…" : "show likely questions"}
          </button>
          {!loading && (
            <span className="text-sm text-ink-soft">
              Built from your lines and this job&apos;s gaps.
            </span>
          )}
        </div>
      ) : questions.length === 0 ? (
        <p className="mt-2 text-sm text-ink-soft">
          No questions came back for this job.
        </p>
      ) : (
        <>
          <QuestionGroup title="About your experience" questions={digIn} />
          <QuestionGroup title="Scenarios for the gaps" questions={scenarios} />
          <p className="mt-3 text-sm text-ink-faint">
            Each question set costs us a little.{" "}
            <a
              href={COFFEE_URL}
              target="_blank"
              rel="noopener noreferrer"
              className={inlineAction}
            >
              Buy me a coffee
            </a>{" "}
            if it helped.
          </p>
        </>
      )}
      {error && <p className="mt-2 text-sm text-error">{error}</p>}
    </div>
  );
}

function QuestionGroup({
  title,
  questions,
}: {
  title: string;
  questions: InterviewQuestion[];
}) {
  const { highlightLine } = useReportEdits();
  if (questions.length === 0) return null;
  return (
    <div className="mt-3">
      <p className="text-sm font-medium text-ink">{title}</p>
      <ul className="mt-1 divide-y divide-line border-y border-line text-sm">
        {questions.map((q) => (
          <li key={q.question} className="space-y-1 py-3">
            <p className="text-ink">{q.question}</p>
            {q.line && (
              <p
                tabIndex={0}
                onMouseEnter={() => highlightLine(q.line!.text)}
                onMouseLeave={() => highlightLine(null)}
                onFocus={() => highlightLine(q.line!.text)}
                onBlur={() => highlightLine(null)}
                className="rounded-sm text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
              >
                &ldquo;{clip(q.line.text, 140)}&rdquo;{" "}
                <span className="font-mono text-xs text-ink-faint">
                  {q.line.where}
                </span>
              </p>
            )}
            <p className="text-ink-soft">
              <span className="mr-2 font-mono text-xs text-ink-faint">
                checking
              </span>
              {q.checking}
            </p>
          </li>
        ))}
      </ul>
    </div>
  );
}

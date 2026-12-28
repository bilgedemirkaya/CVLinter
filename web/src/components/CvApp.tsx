"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import {
  ApiError,
  parseCV,
  recheck,
  type ParseResponse,
  type Profile,
  type SampleMatch,
} from "@/lib/api";
import { Landing } from "@/components/landing/Landing";
import { Report } from "@/components/report/Report";
import {
  ReportEditsProvider,
  useReportEditsState,
} from "@/components/report/ReportEdits";
import { ConfirmDialog } from "@/components/ui/ConfirmDialog";
import { useLeaveWarning } from "@/components/report/useLeaveWarning";
import sampleReport from "@/data/sample-report.json";
import sampleMatch from "@/data/sample-match.json";

type State =
  | { status: "idle" }
  | { status: "parsing"; filename: string }
  | { status: "error"; message: string }
  | { status: "done"; filename: string; result: ParseResponse };

const NO_PROFILE: Profile = { level: null, role: null };

// The sample report: a fictional engineer's CV, analyzed by the real
// pipeline at build time. No upload, instant.
const SAMPLE: State = {
  status: "done",
  filename: "sample-cv.pdf",
  result: sampleReport as unknown as ParseResponse,
};

/* The whole upload-to-report flow. Home starts at the upload box; /sample
   starts on the sample report, so it has a link of its own. */
export function CvApp({ sample = false }: { sample?: boolean }) {
  const router = useRouter();
  const [state, setState] = useState<State>(
    sample ? SAMPLE : { status: "idle" },
  );
  // Level and target role. Asked while the CV parses, changeable from the
  // report. Kept across uploads: it describes the person, not the file.
  const [profile, setProfile] = useState<Profile>(NO_PROFILE);
  const [profileError, setProfileError] = useState<string | null>(null);
  const [confirmReset, setConfirmReset] = useState(false);
  const edits = useReportEditsState(profile.level);
  const profileRef = useRef(profile);
  profileRef.current = profile;
  // Only the latest recheck may land: answers can change faster than a
  // round trip.
  const recheckSeq = useRef(0);

  function startOver() {
    setConfirmReset(false);
    edits.reset();
    if (sample) router.push("/");
    else setState({ status: "idle" });
  }

  function requestReset() {
    if (edits.hasUnsavedWork) setConfirmReset(true);
    else startOver();
  }

  // The report as /parse returns it, re-judged for any answers already given.
  // A failed recheck keeps the unanswered report rather than losing it.
  async function withProfile(result: ParseResponse): Promise<ParseResponse> {
    let answers = profileRef.current;
    if (!answers.level && !answers.role) return result;
    try {
      let findings = await recheck(result, answers);
      // an answer changed while that was in flight: check again for it
      while (profileRef.current !== answers) {
        answers = profileRef.current;
        findings = await recheck(result, answers);
      }
      return { ...result, findings };
    } catch {
      setProfileError("Couldn't apply your answers. Change one to try again.");
      return result;
    }
  }

  function changeProfile(next: Profile) {
    setProfile(next);
    setProfileError(null);
    if (state.status !== "done") return; // applied when the parse lands
    const seq = ++recheckSeq.current;
    recheck(state.result, next)
      .then((findings) => {
        if (seq !== recheckSeq.current) return;
        setState((s) =>
          s.status === "done" ? { ...s, result: { ...s.result, findings } } : s,
        );
      })
      .catch(() => {
        if (seq === recheckSeq.current)
          setProfileError("Couldn't re-check for that answer. Try again.");
      });
  }

  async function handleFile(file: File) {
    edits.reset();
    setProfileError(null);
    setState({ status: "parsing", filename: file.name });
    try {
      const result = await withProfile(await parseCV(file));
      setState({ status: "done", filename: file.name, result });
    } catch (err) {
      const message =
        err instanceof ApiError
          ? err.message
          : // the port hint helps only on a developer's machine
            process.env.NODE_ENV === "development"
            ? "The server isn't reachable. Check that the API is up on port 8001."
            : "We can't read CVs right now. Try again in a few minutes.";
      setState({ status: "error", message });
    }
  }

  const done = state.status === "done";
  useLeaveWarning(done && edits.hasUnsavedWork);

  // The logo lives in the layout, so it asks the page for permission with a
  // cancelable event rather than reaching into this state.
  useEffect(() => {
    if (!done) return;
    function onHome(event: Event) {
      event.preventDefault();
      requestReset();
    }
    window.addEventListener("cvlinter:home", onHome);
    return () => window.removeEventListener("cvlinter:home", onHome);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [done, edits.hasUnsavedWork]);

  return (
    <main className="flex w-full flex-1 flex-col px-6 py-10">
      {done ? (
        <ReportEditsProvider value={edits}>
          <Report
            filename={state.filename}
            result={state.result}
            profile={profile}
            onProfileChange={changeProfile}
            profileError={profileError}
            onReset={requestReset}
            sampleMatch={
              sample ? (sampleMatch as unknown as SampleMatch) : undefined
            }
          />
        </ReportEditsProvider>
      ) : (
        <Landing
          parsing={state.status === "parsing" ? state.filename : null}
          error={state.status === "error" ? state.message : null}
          profile={profile}
          onProfileChange={changeProfile}
          onFile={handleFile}
          onReject={(message) => setState({ status: "error", message })}
        />
      )}

      {confirmReset && (
        <ConfirmDialog
          title="Start over?"
          message="Your edits and fixes for this CV aren't saved anywhere. Starting over discards them."
          confirmLabel="discard and start over"
          onConfirm={startOver}
          onCancel={() => setConfirmReset(false)}
        />
      )}
    </main>
  );
}

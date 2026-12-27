"use client";

import { useEffect, useRef, useState } from "react";
import {
  ApiError,
  exportCV,
  parseCV,
  recheck,
  type ApprovedFix,
  type BulletOrder,
  type ParseResponse,
  type Profile,
} from "@/lib/api";
import { UploadZone } from "@/components/UploadZone";
import {
  ProfileQuestions,
  describeProfile,
} from "@/components/ProfileQuestions";
import { ScoreCard } from "@/components/ScoreCard";
import { ConfirmDialog } from "@/components/ConfirmDialog";
import {
  ExportPreview,
  type LineRef,
} from "@/components/results/ExportPreview";
import { JobMatchPanel } from "@/components/results/JobMatchPanel";
import { PayCheck } from "@/components/results/PayCheck";
import { HeroLint } from "@/components/HeroLint";
import sampleReport from "@/data/sample-report.json";

type State =
  | { status: "idle" }
  | { status: "parsing"; filename: string }
  | { status: "error"; message: string }
  | { status: "done"; filename: string; result: ParseResponse };

// What happens after an upload, in the order the report shows it.
function SectionHeading({ title, id }: { title: string; id?: string }) {
  return (
    <h2
      id={id}
      className="mb-4 mt-12 scroll-mt-6 text-lg font-semibold text-ink"
    >
      {title}
    </h2>
  );
}

const NO_PROFILE: Profile = { level: null, role: null };

// Early in a career, education is the strongest credential, so it moves up.
// Only a default: the user's own reorder always wins.
const JUNIOR_ORDER = ["summary", "education"];
// One shared empty order: a fresh [] each render would look like a new
// order to the preview and re-fetch it on every page update.
const CLASSIC_ORDER: string[] = [];

const SHORTCUTS: [string, string][] = [
  ["u", "upload a CV"],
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
  const [confirmReset, setConfirmReset] = useState(false);
  // Level and target role. Asked while the CV parses, changeable from the
  // report. Kept across uploads: it describes the person, not the file.
  const [profile, setProfile] = useState<Profile>(NO_PROFILE);
  const [editingProfile, setEditingProfile] = useState(false);
  // Bullet order per entry, from step 4's "move" steps. Applies to the
  // preview and the download, like section order.
  const [bulletOrder, setBulletOrder] = useState<BulletOrder>({});
  // The line a job match step asked to open in the preview.
  const [focusLine, setFocusLine] = useState<LineRef | null>(null);
  // The job match panel beside the CV.
  const [matchOpen, setMatchOpen] = useState(false);
  const [profileError, setProfileError] = useState<string | null>(null);
  const profileRef = useRef(profile);
  profileRef.current = profile;
  // Only the latest recheck may land: answers can change faster than a
  // round trip.
  const recheckSeq = useRef(0);
  // The questions appear below the upload box; on a laptop that's below
  // the fold, so they're brought into view when parsing starts.
  const parsingRef = useRef<HTMLDivElement>(null);
  const sectionOrderShown =
    sectionOrder.length > 0
      ? sectionOrder
      : profile.level === "junior"
        ? JUNIOR_ORDER
        : CLASSIC_ORDER;

  function reorderBullets(where: string, order: string[] | null) {
    setBulletOrder((prev) => {
      const next = { ...prev };
      if (order) next[where] = order;
      else delete next[where];
      return next;
    });
  }

  // Beside the CV on a wide screen; under it on a phone, so it's brought
  // into view there.
  function toggleMatch() {
    const opening = !matchOpen;
    setMatchOpen(opening);
    if (opening && window.innerWidth < 1024) {
      requestAnimationFrame(() =>
        document.getElementById("job")?.scrollIntoView({ block: "start" }),
      );
    }
  }

  function openLine(line: LineRef) {
    document.getElementById("fix")?.scrollIntoView({ block: "start" });
    // a new object every time: asking about the same line twice reopens it
    setFocusLine({ ...line });
  }

  function toggleIgnored(key: string) {
    setIgnored((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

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
      const blob = await exportCV(
        result,
        fixes,
        sectionOrderShown,
        bulletOrder,
      );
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
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  useEffect(() => {
    if (state.status === "parsing")
      parsingRef.current?.scrollIntoView({
        behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
          ? "auto"
          : "smooth",
        block: "end",
      });
  }, [state.status]);

  // Anything the user made that a reset would discard.
  const hasUnsavedWork =
    fixes.length > 0 ||
    sectionOrder.length > 0 ||
    Object.keys(bulletOrder).length > 0 ||
    ignored.size > 0;

  function startOver() {
    setConfirmReset(false);
    setBulletOrder({});
    setFocusLine(null);
    setMatchOpen(false);
    setFixes([]);
    setSectionOrder([]);
    setIgnored(new Set());
    setState({ status: "idle" });
  }

  function requestReset() {
    if (hasUnsavedWork) setConfirmReset(true);
    else startOver();
  }

  function resetReportState() {
    setBulletOrder({});
    setFocusLine(null);
    setMatchOpen(false);
    setFixes([]);
    setSectionOrder([]);
    setIgnored(new Set());
  }

  // The report as /parse returns it, re-judged for any answers already given.
  // A failed recheck keeps the unanswered report rather than losing it.
  async function withProfile(result: ParseResponse): Promise<ParseResponse> {
    const answers = profileRef.current;
    if (!answers.level && !answers.role) return result;
    try {
      return { ...result, findings: await recheck(result, answers) };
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
    resetReportState();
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

  // The sample report: a fictional engineer's CV, analyzed by the real
  // pipeline at build time. No upload, no JD gate, instant.
  async function showSample() {
    resetReportState();
    setProfileError(null);
    const result = await withProfile(sampleReport as unknown as ParseResponse);
    setState({ status: "done", filename: "sample-cv.pdf", result });
  }

  const done = state.status === "done";
  // The report shows as soon as the parse lands. The JD step is opt-in from
  // the report header, not a gate in front of it.
  const showReport = done;

  // The logo lives in the layout, so it asks the page for permission with a
  // cancelable event rather than reaching into this state.
  useEffect(() => {
    if (!showReport) return;
    function onHome(event: Event) {
      event.preventDefault();
      requestReset();
    }
    window.addEventListener("cvlinter:home", onHome);
    return () => window.removeEventListener("cvlinter:home", onHome);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [showReport, hasUnsavedWork]);

  return (
    <main
      className={`mx-auto w-full flex-1 px-6 py-10 ${showReport ? (matchOpen ? "max-w-7xl" : "max-w-5xl") : "flex max-w-2xl flex-col justify-center pb-24"}`}
    >
      {!showReport && (
        <>
          <header className="mb-8">
            <HeroLint />
            <p className="mt-4 text-base text-ink-soft">
              For software engineers. Free.
            </p>
          </header>

          <UploadZone
            onFile={handleFile}
            onReject={(message) => setState({ status: "error", message })}
            disabled={state.status === "parsing" || done}
          />
          <p className="mt-3 text-center font-mono text-xs tracking-[0.02em] text-ink-faint">
            Nothing is stored.
          </p>
          <p className="mt-2 text-center">
            <button
              onClick={showSample}
              disabled={state.status === "parsing"}
              className="font-mono text-xs tracking-[0.02em] text-accent transition-colors duration-120 ease-out hover:text-accent-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:pointer-events-none disabled:opacity-50"
            >
              see a sample report →
            </button>
          </p>

          {state.status === "parsing" && (
            <div ref={parsingRef} className="mt-8 scroll-mb-6">
              <div className="flex items-center gap-3">
                <span className="pulse-soft h-2 w-2 rounded-full bg-accent" />
                <p className="text-sm text-ink-soft">
                  Reading{" "}
                  <span className="font-mono text-ink">{state.filename}</span>.
                  About 30 seconds.
                </p>
              </div>
              <div className="mt-6 rounded-lg border border-line bg-surface p-5">
                <p className="mb-4 text-sm text-ink-soft">Optional:</p>
                <ProfileQuestions value={profile} onChange={changeProfile} />
              </div>
            </div>
          )}

          {state.status === "error" && (
            <div className="mt-8 rounded-md border border-error/40 bg-error/8 px-4 py-3 text-sm text-ink">
              {state.message}
            </div>
          )}
        </>
      )}

      {showReport && (
        <>
          {/* Report header: context line, verdict, actions. One place for
              each fact — severity tallies live in the worklist, the file
              name appears once, and only real actions get button weight. */}
          <header className="mb-2">
            <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
              <p className="font-mono text-xs tracking-[0.02em] text-ink-faint">
                read <span className="text-ink-soft">{state.filename}</span>
                {" · "}
                {describeProfile(profile) ? (
                  <>
                    checked as{" "}
                    <span className="text-ink-soft">
                      {describeProfile(profile)}
                    </span>
                  </>
                ) : (
                  "level and role not set"
                )}{" "}
                <button
                  type="button"
                  aria-expanded={editingProfile}
                  onClick={() => setEditingProfile((v) => !v)}
                  className="text-accent transition-colors duration-120 ease-out hover:text-accent-hover focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  {editingProfile ? "done" : "change"}
                </button>
              </p>
              <div className="flex items-center gap-4">
                <button
                  onClick={requestReset}
                  className="font-mono text-xs tracking-[0.02em] text-ink-faint transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                >
                  Reset
                </button>
              </div>
            </div>

            {editingProfile && (
              <div className="mt-4 rounded-lg border border-line bg-surface p-5">
                <ProfileQuestions value={profile} onChange={changeProfile} />
              </div>
            )}
            {profileError && (
              <p className="mt-2 text-sm text-error">{profileError}</p>
            )}
          </header>
          {state.result.score && (
            <div id="score" className="mt-4 scroll-mt-6">
              <ScoreCard score={state.result.score} />
            </div>
          )}

          <SectionHeading title="What you could earn next" id="pay" />
          {/* keyed by file: a new CV starts from its own years and place */}
          <PayCheck
            key={`pay:${state.filename}`}
            inputs={state.result.pay_inputs}
            level={profile.level}
          />

          <SectionHeading title="Your CV" id="fix" />
          {/* The job match sits beside the CV, so tailoring steps and the
              lines they touch are on screen together. */}
          <div
            className={
              matchOpen
                ? "lg:grid lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)] lg:items-start lg:gap-8"
                : ""
            }
          >
            <ExportPreview
              result={state.result}
              fixes={fixes}
              sectionOrder={sectionOrderShown}
              bulletOrder={bulletOrder}
              focusLine={focusLine}
              ignored={ignored}
              exporting={exporting}
              onDownload={() => handleExport(state.result)}
              onRevert={(fix) =>
                setFixes((prev) => prev.filter((f) => f !== fix))
              }
              onToggleIgnore={toggleIgnored}
              onEdit={addFix}
              onReorder={setSectionOrder}
              matchOpen={matchOpen}
              onToggleMatch={toggleMatch}
            />
            {/* hidden, not unmounted, when closed: a match isn't lost (or
                paid for twice) by closing it. Keyed by file: a new CV never
                shows the last CV's match. */}
            <div
              id="job"
              hidden={!matchOpen}
              className="mt-8 lg:sticky lg:top-4 lg:mt-0 lg:max-h-[calc(100vh-2rem)] lg:overflow-y-auto"
            >
              <JobMatchPanel
                key={`job:${state.filename}`}
                result={state.result}
                fixes={fixes}
                bulletOrder={bulletOrder}
                onReorderBullets={reorderBullets}
                onEdit={addFix}
                onRevert={(fix) =>
                  setFixes((prev) => prev.filter((f) => f !== fix))
                }
                onFocusLine={openLine}
              />
            </div>
          </div>
        </>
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

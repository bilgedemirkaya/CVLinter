"use client";

import { useState } from "react";
import {
  ApiError,
  exportCV,
  type ParseResponse,
  type Profile,
} from "@/lib/api";
import {
  ProfileQuestions,
  describeProfile,
} from "@/components/ProfileQuestions";
import { CvEditor } from "@/components/cv/CvEditor";
import { JobMatchPanel } from "@/components/match/JobMatchPanel";
import { quietAction, textAction } from "@/components/ui/styles";
import { PayCheck } from "./PayCheck";
import { useReportEdits } from "./ReportEdits";
import { ScoreCard } from "./ScoreCard";

/* The report, top to bottom: what was read and how, the pay range (the
   part people want to see first), the read score, then the CV with the
   job match beside it. */
export function Report({
  filename,
  result,
  profile,
  onProfileChange,
  profileError,
  onReset,
}: {
  filename: string;
  result: ParseResponse;
  profile: Profile;
  onProfileChange: (next: Profile) => void;
  profileError: string | null;
  onReset: () => void;
}) {
  const edits = useReportEdits();
  const [editingProfile, setEditingProfile] = useState(false);
  const [matchOpen, setMatchOpen] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);
  const profileText = describeProfile(profile);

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

  async function download() {
    setExporting(true);
    setExportError(null);
    try {
      const blob = await exportCV(
        result,
        edits.fixes,
        edits.sectionOrder,
        edits.bulletOrder,
      );
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "cvlinter-ats-safe.pdf";
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setExportError(
        err instanceof ApiError
          ? err.message
          : "The PDF couldn't be made. Try again.",
      );
    } finally {
      setExporting(false);
    }
  }

  return (
    <div className={`mx-auto w-full ${matchOpen ? "max-w-7xl" : "max-w-5xl"}`}>
      <header className="mb-2">
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
          <p className="font-mono text-xs tracking-[0.02em] text-ink-faint">
            read <span className="text-ink-soft">{filename}</span>
            {" · "}
            {profileText ? (
              <>
                checked as <span className="text-ink-soft">{profileText}</span>
              </>
            ) : (
              "level and role not set"
            )}{" "}
            <button
              type="button"
              aria-expanded={editingProfile}
              onClick={() => setEditingProfile((v) => !v)}
              className={textAction}
            >
              {editingProfile ? "done" : "change"}
            </button>
          </p>
          <button onClick={onReset} className={quietAction}>
            Reset
          </button>
        </div>
        {editingProfile && (
          <div className="mt-4 rounded-lg border border-line bg-surface p-5">
            <ProfileQuestions value={profile} onChange={onProfileChange} />
          </div>
        )}
        {profileError && (
          <p className="mt-2 text-sm text-error">{profileError}</p>
        )}
      </header>

      {!result.software_cv && (
        <p className="mt-4 rounded-lg border border-warn/40 bg-warn/10 px-4 py-3 text-sm text-ink">
          This doesn&apos;t look like a software engineer&apos;s CV. Cvlinter is
          built for software roles, so the pay range, job match and some checks
          may be off.
        </p>
      )}

      <div className="mt-4">
        <PayCheck inputs={result.pay_inputs} level={profile.level} />
      </div>

      {result.score && (
        <div className="mt-6">
          <ScoreCard score={result.score} reader={result.reader} />
        </div>
      )}

      {exportError && <p className="mt-3 text-sm text-error">{exportError}</p>}
      {/* The job match sits beside the CV, so tailoring steps and the
          lines they touch are on screen together. */}
      <div
        id="fix"
        className={`mt-4 scroll-mt-4 ${
          matchOpen
            ? "lg:grid lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)] lg:items-start lg:gap-8"
            : ""
        }`}
      >
        <CvEditor
          result={result}
          exporting={exporting}
          onDownload={download}
          matchOpen={matchOpen}
          onToggleMatch={toggleMatch}
        />
        {/* hidden, not unmounted, when closed: a match isn't lost (or paid
            for twice) by closing it */}
        <div
          id="job"
          hidden={!matchOpen}
          className="mt-8 lg:sticky lg:top-4 lg:mt-0 lg:max-h-[calc(100vh-2rem)] lg:overflow-y-auto"
        >
          <JobMatchPanel
            result={result}
            profile={profile}
            onClose={toggleMatch}
          />
        </div>
      </div>
    </div>
  );
}

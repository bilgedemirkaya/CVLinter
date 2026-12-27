import type { PreviewResponse } from "@/lib/api";
import {
  outlineButton,
  primaryButton,
  quietAction,
} from "@/components/ui/styles";

export type ViewMode = "preview" | "problems" | "diff";

/* The three views are the core of the tool, so the switch reads as the
   primary control: colour-coded per mode (the same colours the annotations
   and diff use), tinted and underlined when active. */
const MODES: { id: ViewMode; label: string; dot: string; on: string }[] = [
  {
    id: "preview",
    label: "preview",
    dot: "bg-info",
    on: "bg-info/10 text-info border-info",
  },
  {
    id: "problems",
    label: "problems",
    dot: "bg-warn",
    on: "bg-warn/10 text-warn border-warn",
  },
  {
    id: "diff",
    label: "changes",
    dot: "bg-good",
    on: "bg-good/10 text-good border-good",
  },
];

function ModeSwitch({
  mode,
  problemCount,
  hasChanges,
  onChange,
}: {
  mode: ViewMode;
  problemCount: number;
  hasChanges: boolean;
  onChange: (mode: ViewMode) => void;
}) {
  return (
    <div
      role="tablist"
      aria-label="Preview mode"
      className="flex shrink-0 divide-x divide-line overflow-hidden rounded-md border border-line-strong"
    >
      {MODES.map(({ id, label, dot, on }) => {
        const active = mode === id;
        return (
          <button
            key={id}
            role="tab"
            aria-selected={active}
            disabled={id === "diff" && !hasChanges}
            onClick={() => onChange(id)}
            className={`flex items-center gap-2 border-b-2 px-4 py-2 font-mono text-sm transition-colors duration-120 ease-out focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-40 ${
              active
                ? `${on} font-medium`
                : "border-transparent text-ink-faint hover:bg-elevated hover:text-ink-soft"
            }`}
          >
            <span className={`h-1.5 w-1.5 rounded-full ${dot}`} aria-hidden />
            {label}
            {id === "problems" && (
              <span className="tabular-nums">({problemCount})</span>
            )}
          </button>
        );
      })}
    </div>
  );
}

const CHIP = "shrink-0 rounded-sm border px-1.5 py-0.5 font-mono text-xs";

// Page count of the download, warned when it runs longer than the CV did.
function StatusChip({
  preview,
  updating,
}: {
  preview: PreviewResponse | null;
  updating: boolean;
}) {
  if (updating) {
    return (
      <span className={`${CHIP} border-line text-ink-soft`}>updating…</span>
    );
  }
  if (!preview) return null;
  const pages = `${preview.pages} ${preview.pages === 1 ? "page" : "pages"}`;
  if (preview.pages > preview.target_pages) {
    return (
      <span className={`${CHIP} border-warn/40 text-warn`}>
        {pages} · your CV is {preview.target_pages}
      </span>
    );
  }
  return <span className={`${CHIP} border-line text-ink-faint`}>{pages}</span>;
}

/* One row: page fit on the left; the mode switch and the actions on the
   right. It sticks while the document scrolls past it. */
export function CvToolbar({
  preview,
  updating,
  mode,
  onModeChange,
  problemCount,
  hasChanges,
  ignoredCount,
  onRestoreIgnored,
  matchOpen,
  onToggleMatch,
  exporting,
  onDownload,
}: {
  preview: PreviewResponse | null;
  updating: boolean;
  mode: ViewMode;
  onModeChange: (mode: ViewMode) => void;
  problemCount: number;
  hasChanges: boolean;
  ignoredCount: number;
  onRestoreIgnored: () => void;
  matchOpen: boolean;
  onToggleMatch: () => void;
  exporting: boolean;
  onDownload: () => void;
}) {
  return (
    <div className="mb-3 shrink-0 lg:sticky lg:top-0 lg:z-20 lg:bg-base lg:pb-3 lg:pt-4">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        {/* a wrapper even when empty, so the actions stay on the right */}
        <div className="flex min-w-0 items-center gap-2">
          <StatusChip preview={preview} updating={updating} />
        </div>
        {/* wraps rather than shrinking: on a phone the download button
            used to sit off the right edge of the screen */}
        <div className="flex flex-wrap items-center justify-end gap-3">
          {mode === "problems" && ignoredCount > 0 && (
            <button onClick={onRestoreIgnored} className={quietAction}>
              {ignoredCount} ignored · restore
            </button>
          )}
          <ModeSwitch
            mode={mode}
            problemCount={problemCount}
            hasChanges={hasChanges}
            onChange={onModeChange}
          />
          <button
            type="button"
            onClick={onToggleMatch}
            aria-expanded={matchOpen}
            className={
              matchOpen
                ? `${outlineButton} bg-accent/10 hover:bg-accent/10`
                : primaryButton
            }
          >
            {matchOpen ? "close match" : "match a role"}
          </button>
          <button
            onClick={onDownload}
            disabled={exporting}
            className={outlineButton}
          >
            {exporting ? "making PDF…" : "download"}
          </button>
        </div>
      </div>
      {/* the editing affordance, until the first change proves it landed */}
      {!hasChanges && mode !== "diff" && (
        <p className="mt-2 font-mono text-xs text-ink-faint">
          click any line to edit it
        </p>
      )}
    </div>
  );
}

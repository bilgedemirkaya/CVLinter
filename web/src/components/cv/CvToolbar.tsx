import type { PreviewResponse } from "@/lib/api";
import {
  outlineButton,
  primaryButton,
  quietAction,
} from "@/components/ui/styles";

export type ViewMode = "preview" | "problems" | "diff" | "text";

const MODES: { id: ViewMode; label: string }[] = [
  { id: "preview", label: "preview" },
  { id: "problems", label: "problems" },
  { id: "diff", label: "changes" },
  { id: "text", label: "plain text" },
];

/* Editor tabs on the pane's top edge, the active one underlined in the
   accent. Only "problems" carries a dot, because only it asks for
   something. On a phone the tabs share the width in two rows. */
function ModeTabs({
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
      className="grid grid-cols-2 border-b border-line sm:flex sm:flex-1"
    >
      {MODES.map(({ id, label }) => {
        const active = mode === id;
        return (
          <button
            key={id}
            role="tab"
            aria-selected={active}
            disabled={id === "diff" && !hasChanges}
            onClick={() => onChange(id)}
            className={`-mb-px flex items-center justify-center gap-2 border-b-2 px-4 py-2 font-mono text-sm transition-colors duration-120 ease-out focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:cursor-not-allowed disabled:opacity-40 ${
              active
                ? "border-accent font-medium text-ink"
                : "border-transparent text-ink-faint hover:text-ink-soft"
            }`}
          >
            {id === "problems" && problemCount > 0 && (
              <span className="h-1.5 w-1.5 rounded-full bg-warn" aria-hidden />
            )}
            {label}
            {id === "problems" && (
              <span className="tabular-nums">{problemCount}</span>
            )}
          </button>
        );
      })}
    </div>
  );
}

// The page count of the download, warned when it runs longer than the CV.
function PageCount({
  preview,
  updating,
}: {
  preview: PreviewResponse | null;
  updating: boolean;
}) {
  if (updating) return <>updating…</>;
  if (!preview) return null;
  const pages = `${preview.pages} ${preview.pages === 1 ? "page" : "pages"}`;
  if (preview.pages > preview.target_pages) {
    return (
      <span className="text-warn">
        {pages}, your CV is {preview.target_pages}
      </span>
    );
  }
  return <>{pages}</>;
}

// What the squiggle colours mean, drawn in the squiggles themselves.
function Legend() {
  return (
    <>
      <span className="underline decoration-warn decoration-wavy underline-offset-4">
        fix
      </span>
      <span className="underline decoration-info decoration-wavy underline-offset-4">
        consider
      </span>
    </>
  );
}

/* Tabs and the two buttons on one row that never changes width, then one
   muted line: pages, where you are in the problems, what the colours mean,
   and how to edit. It sticks while the document scrolls past it. */
export function CvToolbar({
  preview,
  updating,
  mode,
  onModeChange,
  problemCount,
  clean,
  position,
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
  // no problems at all, not just none left after ignoring
  clean: boolean;
  // "3 of 6" once n or p has moved through the flagged lines
  position: string | null;
  hasChanges: boolean;
  ignoredCount: number;
  onRestoreIgnored: () => void;
  matchOpen: boolean;
  onToggleMatch: () => void;
  exporting: boolean;
  onDownload: () => void;
}) {
  // wide: only where there's a keyboard to press n or p on
  const notes: { key: string; node: React.ReactNode; wide?: boolean }[] = [
    {
      key: "pages",
      node: <PageCount preview={preview} updating={updating} />,
    },
  ];
  if (mode === "problems" && problemCount > 0) {
    notes.push({
      key: "nav",
      node: position ?? "press n or p to step through",
      wide: true,
    });
    notes.push({ key: "legend", node: <Legend /> });
  }
  if (clean && mode !== "diff") {
    notes.push({
      key: "clean",
      node: "Cleanly parsed. Your formatting is doing its job.",
    });
  }
  if (mode === "problems" && ignoredCount > 0) {
    notes.push({
      key: "ignored",
      node: (
        <button onClick={onRestoreIgnored} className={quietAction}>
          {ignoredCount} ignored · restore
        </button>
      ),
    });
  }
  // the editing affordance, until the first change proves it landed
  if (!hasChanges && mode !== "diff" && mode !== "text") {
    notes.push({ key: "edit", node: "click any line to edit it" });
  }

  return (
    <div className="mb-3 shrink-0 lg:sticky lg:top-0 lg:z-20 lg:bg-base lg:pb-3 lg:pt-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:gap-4">
        <ModeTabs
          mode={mode}
          problemCount={problemCount}
          hasChanges={hasChanges}
          onChange={onModeChange}
        />
        <div className="grid grid-cols-2 gap-3 sm:flex sm:pb-1">
          <button
            type="button"
            onClick={onToggleMatch}
            aria-pressed={matchOpen}
            className={`${outlineButton} ${matchOpen ? "bg-accent/10" : ""}`}
          >
            match a role
          </button>
          <button
            onClick={onDownload}
            disabled={exporting}
            className={primaryButton}
          >
            {exporting ? "making PDF…" : "download"}
          </button>
        </div>
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 font-mono text-xs text-ink-faint">
        {notes.map(({ key, node, wide }, i) => (
          <span
            key={key}
            className={`items-center gap-2 ${wide ? "hidden sm:flex" : "flex"}`}
          >
            {i > 0 && <span aria-hidden>·</span>}
            {node}
          </span>
        ))}
      </div>
    </div>
  );
}

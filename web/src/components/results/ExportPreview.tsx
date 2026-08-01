"use client";

import { useEffect, useRef, useState } from "react";
import {
  ApiError,
  previewCV,
  type ParseResponse,
  type PreviewResponse,
} from "@/lib/api";
import { Eyebrow } from "@/components/Eyebrow";
import type { ApprovedFix } from "@/components/FixFlow";

/* The export, live: the same document the download is built from, at the
   same fit step, rendered at true A4 width and zoomed to the pane. Dashed
   edges mark where pages end; the page badge is the real count from the
   same layout the PDF gets. Approved fixes appear washed in the text
   itself; the changelog toggle lists each one with revert and copy.

   Lines are directly editable: click, type, Enter or click away to save
   (Escape cancels). A saved edit becomes a fix like any other — keyed on
   the line's pre-fix original (data-source, set server side), so editing
   an already-revised line replaces its fix instead of stacking. Empty
   edits are rejected; deleting content is not a side effect we allow.

   The document renders in a shadow root, not an iframe: same style
   isolation, but it paints and scrolls like normal content. All CV content
   is escaped server side (test-pinned), innerHTML never executes script
   elements, and committed text travels as data for the server to escape. */

function downloadChangeList(fixes: ApprovedFix[]) {
  const lines = [
    "# Cvlinter: your approved changes",
    "",
    "Every line below was approved by you, in your own words.",
    "",
  ];
  for (const fix of fixes) {
    lines.push(
      `## ${fix.where}`,
      "",
      `- before: ${fix.original}`,
      `- after:  ${fix.revised}`,
      "",
    );
  }
  const blob = new Blob([lines.join("\n")], { type: "text/markdown" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "cvlinter-changes.md";
  a.click();
  URL.revokeObjectURL(url);
}

const quietAction =
  "shrink-0 font-mono text-xs text-ink-faint transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent";

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <button
      onClick={async () => {
        await navigator.clipboard.writeText(text);
        setCopied(true);
        setTimeout(() => setCopied(false), 1500);
      }}
      className={quietAction}
    >
      {copied ? "copied" : "copy"}
    </button>
  );
}

function PageBadge({ preview }: { preview: PreviewResponse }) {
  const pages = `${preview.pages} ${preview.pages === 1 ? "page" : "pages"}`;
  if (preview.pages > preview.target_pages) {
    return (
      <span className="text-warn">
        runs to {pages}, your CV is {preview.target_pages}
      </span>
    );
  }
  if (preview.pages < preview.target_pages) {
    return <>fits {pages}, tighter than your CV</>;
  }
  return <>fits {pages}, matches your CV</>;
}

export function ExportPreview({
  result,
  fixes,
  sectionOrder,
  exporting,
  onDownload,
  onRevert,
  onEdit,
  onReorder,
}: {
  result: ParseResponse;
  fixes: ApprovedFix[];
  sectionOrder: string[];
  exporting: boolean;
  onDownload: () => void;
  onRevert: (fix: ApprovedFix) => void;
  onEdit: (fix: ApprovedFix) => void;
  onReorder: (order: string[]) => void;
}) {
  const [preview, setPreview] = useState<PreviewResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [updating, setUpdating] = useState(false);
  const [showLog, setShowLog] = useState(false);
  const hostRef = useRef<HTMLDivElement>(null);
  // Stable handles for the shadow root's one-time event wiring: the click
  // handler lives as long as the root, the edit callback can change per
  // render.
  const onEditRef = useRef(onEdit);
  onEditRef.current = onEdit;
  const onReorderRef = useRef(onReorder);
  onReorderRef.current = onReorder;
  const previewRef = useRef<PreviewResponse | null>(null);
  const editWiredRef = useRef(false);
  // The one line being edited right now: starting an edit elsewhere commits
  // it first, so an edit can never be left dangling (blur alone isn't a
  // reliable signal when the window loses focus).
  const activeEditRef = useRef<{
    el: HTMLElement;
    finish: (commit: boolean) => void;
  } | null>(null);

  useEffect(() => {
    let stale = false;
    setUpdating(true);
    previewCV(result, fixes, sectionOrder)
      .then((response) => {
        if (stale) return;
        setPreview(response);
        previewRef.current = response;
        setError(null);
      })
      .catch((err) => {
        if (stale) return;
        setError(
          err instanceof ApiError
            ? err.message
            : "The preview couldn't be loaded.",
        );
      })
      .finally(() => {
        if (!stale) setUpdating(false);
      });
    return () => {
      stale = true;
    };
  }, [result, fixes, sectionOrder]);

  // Project the server document into the shadow root, draw the page edges
  // in unscaled A4 coordinates, then zoom the sheet to the pane width
  // (re-zoomed whenever the pane is resized via the divider).
  useEffect(() => {
    const host = hostRef.current;
    if (!host || !preview) return;
    const root = host.shadowRoot ?? host.attachShadow({ mode: "open" });

    if (!editWiredRef.current) {
      editWiredRef.current = true;
      root.addEventListener("click", (event) => {
        const target = event.target as Element | null;
        // section move controls come first: they sit inside the heading
        const mover = target?.closest?.("[data-move]") as HTMLElement | null;
        if (mover) {
          event.preventDefault();
          const current = previewRef.current;
          const key = mover.dataset.section;
          if (!current || !key) return;
          const order = [...current.sections];
          const at = order.indexOf(key);
          const to = mover.dataset.move === "up" ? at - 1 : at + 1;
          if (at < 0 || to < 0 || to >= order.length) return;
          [order[at], order[to]] = [order[to], order[at]];
          onReorderRef.current(order);
          return;
        }
        // links in the document must never navigate the report away
        if (target?.closest?.("a")) {
          event.preventDefault();
          return;
        }
        const line = target?.closest?.("[data-source]") as HTMLElement | null;
        if (line && !line.isContentEditable) beginEdit(line);
      });
    }

    function beginEdit(line: HTMLElement) {
      activeEditRef.current?.finish(true);
      // add slots ("+ phone") start empty: the placeholder is a prompt,
      // not content
      const isAdd = line.classList.contains("add-slot");
      const before = line.textContent ?? "";
      if (isAdd) line.textContent = "";
      line.setAttribute("contenteditable", "plaintext-only");
      if (!line.isContentEditable) line.setAttribute("contenteditable", "true");

      const finish = (commit: boolean) => {
        if (activeEditRef.current?.el === line) activeEditRef.current = null;
        line.removeEventListener("blur", onBlur);
        line.removeEventListener("keydown", onKey);
        line.removeAttribute("contenteditable");
        const revised = (line.textContent ?? "").replace(/\s+/g, " ").trim();
        const unchanged = revised === before.replace(/\s+/g, " ").trim();
        // an empty edit is a delete, and deleting content is never a side
        // effect: restore and do nothing
        if (!commit || !revised || unchanged) {
          line.textContent = before;
          return;
        }
        onEditRef.current({
          where: line.dataset.where || "document",
          rule: isAdd ? "added" : "edited",
          original: line.dataset.source ?? before,
          revised,
        });
      };
      const onBlur = () => finish(true);
      const onKey = (event: KeyboardEvent) => {
        if (event.key === "Enter") {
          event.preventDefault();
          finish(true);
          line.blur();
        } else if (event.key === "Escape") {
          event.preventDefault();
          finish(false);
          line.blur();
        }
      };
      activeEditRef.current = { el: line, finish };
      line.addEventListener("blur", onBlur);
      line.addEventListener("keydown", onKey);
      line.focus();
    }
    const doc = new DOMParser().parseFromString(preview.html, "text/html");
    const style = doc.querySelector("style")?.textContent ?? "";
    root.innerHTML = `<style>${style}</style><div class="sheet">${doc.body.innerHTML}</div>`;
    const sheet = root.querySelector(".sheet") as HTMLElement;

    const sheetHeight = sheet.scrollHeight;
    for (
      let page = 1;
      preview.vmargin_px + page * preview.page_content_px < sheetHeight;
      page++
    ) {
      const edge = document.createElement("div");
      edge.className = "page-edge";
      edge.style.top = `${preview.vmargin_px + page * preview.page_content_px}px`;
      const label = document.createElement("span");
      label.textContent = `page ${page + 1}`;
      edge.appendChild(label);
      sheet.appendChild(edge);
    }

    const applyZoom = () => {
      sheet.style.zoom = String(host.clientWidth / preview.sheet_width_px);
    };
    applyZoom();
    const observer = new ResizeObserver(applyZoom);
    observer.observe(host);
    return () => observer.disconnect();
  }, [preview]);

  return (
    <aside className="mt-8 lg:sticky lg:top-6 lg:mt-0 lg:flex lg:h-[calc(100vh-3rem)] lg:flex-col">
      <div className="mb-3 flex shrink-0 items-end justify-between gap-4">
        <div>
          <Eyebrow>Preview</Eyebrow>
          <p className="font-mono text-xs tracking-[0.02em] text-ink-faint">
            {updating ? (
              <span className="text-ink-soft">updating…</span>
            ) : preview ? (
              <PageBadge preview={preview} />
            ) : (
              " "
            )}
          </p>
          {preview && !updating && fixes.length === 0 && (
            <p className="font-mono text-xs tracking-[0.02em] text-ink-faint">
              click a line to edit it
            </p>
          )}
        </div>
        <button
          onClick={onDownload}
          disabled={exporting}
          className="shrink-0 rounded-md border border-accent px-4 py-2 font-mono text-sm font-medium text-accent transition-colors duration-120 ease-out hover:bg-accent/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base disabled:pointer-events-none disabled:opacity-50"
        >
          {exporting ? "rendering…" : "download"}
        </button>
      </div>

      {error ? (
        <div className="rounded-md border border-line bg-surface px-4 py-6 text-center text-sm text-ink-soft">
          {error}
        </div>
      ) : (
        <div
          ref={hostRef}
          role="document"
          aria-label="Preview of the PDF download"
          className="h-[70vh] w-full overflow-y-auto overflow-x-hidden rounded-md border border-line bg-white lg:h-auto lg:min-h-0 lg:flex-1"
        />
      )}

      {/* Changes live in the document itself (washed lines); this ledger
          sits below it with a capped height, so a growing changelog can
          never squeeze the document. */}
      {fixes.length > 0 && (
        <div className="mt-3 shrink-0 rounded-md border border-line bg-surface">
          <div className="flex items-center justify-between px-3 py-2">
            <button
              onClick={() => setShowLog((v) => !v)}
              aria-expanded={showLog}
              className={quietAction}
            >
              <span aria-hidden>{showLog ? "▾" : "▸"}</span> changelog (
              {fixes.length})
            </button>
            {showLog && (
              <button
                onClick={() => downloadChangeList(fixes)}
                className={quietAction}
              >
                download list
              </button>
            )}
          </div>
          {showLog && (
            <ul className="max-h-40 space-y-3 overflow-y-auto border-t border-line p-3">
              {fixes.map((fix, i) => {
                const added = fix.original.startsWith("__add-");
                return (
                  <li key={i} className="font-mono text-xs leading-relaxed">
                    <div className="mb-1 flex items-center justify-between gap-3">
                      <span className="truncate text-ink-faint">
                        {fix.where} <span aria-hidden>·</span> {fix.rule}
                      </span>
                      <div className="flex shrink-0 gap-3">
                        <CopyButton text={fix.revised} />
                        <button
                          onClick={() => onRevert(fix)}
                          className="shrink-0 font-mono text-xs text-ink-faint transition-colors duration-120 ease-out hover:text-error focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
                        >
                          revert
                        </button>
                      </div>
                    </div>
                    {!added && (
                      <p className="rounded-sm bg-error/10 px-2 py-1 text-ink-faint">
                        <span
                          className="mr-2 select-none text-error"
                          aria-hidden
                        >
                          -
                        </span>
                        {fix.original}
                      </p>
                    )}
                    <p className="mt-0.5 rounded-sm bg-good/10 px-2 py-1 text-ink">
                      <span className="mr-2 select-none text-good" aria-hidden>
                        +
                      </span>
                      {fix.revised}
                    </p>
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      )}
    </aside>
  );
}

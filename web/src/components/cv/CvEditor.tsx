"use client";

import { useEffect, useRef, useState } from "react";
import {
  ApiError,
  findingKey,
  flagFinding,
  lintLine,
  previewCV,
  type ParseResponse,
  type PreviewResponse,
} from "@/lib/api";
import { inlineAction, quietAction } from "@/components/ui/styles";
import { isTyping } from "@/lib/keys";
import { useReportEdits, type LineRef } from "@/components/report/ReportEdits";
import { CvToolbar, type ViewMode } from "./CvToolbar";
import { markerText, placeBoldBar, toggleBold } from "./document/bold";
import { DIFF_CSS, transformToDiff } from "./document/diff";
import {
  HIGHLIGHT_CSS,
  KEY_SEPARATOR,
  PROBLEMS_CSS,
  applyQuickFix,
  byPriority,
  fillTooltip,
  firstMessage,
  hasWord,
  lineForText,
  liveFindings,
  transformToProblems,
  verdictFor,
  type LineQuickFix,
} from "./document/problems";

/* The preview is the product's main surface: the same document the
   download is built from, at the same fit step, rendered at true A4 width
   and zoomed to the pane. Three modes:

   - preview: the clean document. Lines are directly editable (click,
     type, Enter or click away to save; Escape cancels), headings move
     sections, missing contact fields show add slots.
   - problems: every finding annotated in place, on the line it concerns;
     what has no line lands in a dismissible strip under the pane, never in
     the document. The CV opens here when it has problems, and n / p step
     through the flagged lines. Rewriting a flagged line re-runs the deterministic rules
     on it and answers "is it better now?" right under the line.
   - diff: GitHub-PR-style review of every change, with inline revert.

   A saved edit becomes a fix like any other, keyed on the line's pre-fix
   original (data-source, set server side), so editing an already-revised
   line replaces its fix instead of stacking. Clearing a line deletes it: the
   fix carries an empty revision, the server renders nothing for it, and the
   diff lists it under "removed" with a revert.

   The document renders in a shadow root, not an iframe: same style
   isolation, but it paints and scrolls like normal content. All CV content
   is escaped server side (test-pinned), innerHTML never executes script
   elements, and typed text travels as data for the server to escape. */

// The view a CV opens in: its problems, when it has any.
function startMode(result: ParseResponse): ViewMode {
  return result.findings.length > 0 ? "problems" : "preview";
}

// How long the problem tooltip waits before closing once the pointer has
// left both the flagged text and the tooltip.
const TIP_GRACE_MS = 250;

// A4 at 96dpi is 1123px; +2 for the pane's borders. The pane grows with the
// document up to this, then scrolls, so one page is never taller than a page.
const MAX_PANE_PX = 1125;

export function CvEditor({
  result,
  exporting,
  onDownload,
  matchOpen,
  onToggleMatch,
}: {
  result: ParseResponse;
  exporting: boolean;
  onDownload: () => void;
  // the job match panel beside the CV
  matchOpen: boolean;
  onToggleMatch: () => void;
}) {
  const edits = useReportEdits();
  const { fixes, sectionOrder, bulletOrder, ignored, focusLine, highlight } =
    edits;
  const [preview, setPreview] = useState<PreviewResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [updating, setUpdating] = useState(false);
  const [viewMode, setViewMode] = useState<ViewMode>(() => startMode(result));
  // which flagged line n / p last moved to, and how many there are
  const [navAt, setNavAt] = useState<{ at: number; of: number } | null>(null);
  const navAtRef = useRef(navAt);
  navAtRef.current = navAt;
  // rewrites re-checked this session, keyed by the line's original text;
  // bumping the tick re-projects the document with fresh verdicts
  const feedbackRef = useRef<Map<string, string>>(new Map());
  const [lintTick, setLintTick] = useState(0);
  // problems with no line to sit under, shown under the pane instead of
  // inside the document
  const [offPageNotes, setOffPageNotes] = useState<string[]>([]);
  // the most urgent problem's message, for "Start with"
  const [startWith, setStartWith] = useState<string | null>(null);
  // no changes left = nothing to diff
  const mode = viewMode === "diff" && fixes.length === 0 ? "preview" : viewMode;
  const deletions = fixes.filter((f) => !f.revised);
  const findings = liveFindings(result.findings, fixes);
  // a line with a verdict shows the verdict, not its old problems
  const visibleProblems = findings.filter(
    (f) =>
      !ignored.has(findingKey(f)) && !feedbackRef.current.has(f.detected_value),
  ).length;

  const hostRef = useRef<HTMLDivElement>(null);
  // "open this line": waits for the next projection if the pane isn't
  // showing an editable document yet
  const pendingFocusRef = useRef<LineRef | null>(null);
  const focusPendingRef = useRef<(() => void) | null>(null);
  // The shadow root's event handlers are wired once and live as long as the
  // root; they read the latest values through these refs.
  const editsRef = useRef(edits);
  editsRef.current = edits;
  const resultRef = useRef(result);
  resultRef.current = result;
  const modeRef = useRef(mode);
  modeRef.current = mode;
  const previewRef = useRef<PreviewResponse | null>(null);
  const editWiredRef = useRef(false);
  const tipRef = useRef<HTMLElement | null>(null);
  // the line whose problems the tooltip is showing, for its quick fixes
  const tipLineRef = useRef<HTMLElement | null>(null);
  const barRef = useRef<HTMLElement | null>(null);
  const hideTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  // shows the tooltip under a flagged line; set per projection
  const showTipRef = useRef<((line: HTMLElement) => void) | null>(null);
  // The one line being edited right now: starting an edit elsewhere commits
  // it first, so an edit can never be left dangling (blur alone isn't a
  // reliable signal when the window loses focus).
  const activeEditRef = useRef<{
    el: HTMLElement;
    finish: (commit: boolean) => void;
  } | null>(null);

  // A verdict answers an edit. Once that edit is reverted, the line is the
  // original again and gets its original problems back, not the verdict.
  useEffect(() => {
    const live = new Set(fixes.map((f) => f.original));
    for (const original of [...feedbackRef.current.keys()]) {
      if (!live.has(original)) feedbackRef.current.delete(original);
    }
  }, [fixes]);

  useEffect(() => {
    let stale = false;
    setUpdating(true);
    previewCV(result, fixes, sectionOrder, bulletOrder)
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
  }, [result, fixes, sectionOrder, bulletOrder]);

  // Project the server document into the shadow root (transformed for the
  // active mode), draw the page edges in unscaled A4 coordinates, then
  // zoom the sheet to the pane width (re-zoomed on divider resize).
  useEffect(() => {
    const host = hostRef.current;
    if (!host || !preview) return;
    const root = host.shadowRoot ?? host.attachShadow({ mode: "open" });

    const hideTip = () => {
      if (tipRef.current) tipRef.current.style.display = "none";
    };
    const hideBar = () => {
      if (barRef.current) barRef.current.style.display = "none";
    };

    /* The rewrite loop: re-run the deterministic rules on the changed line
       and answer under it (bullets and summary only; problems view).
       Nothing to re-check when the line is gone. */
    function recheckAfterEdit(
      line: HTMLElement,
      original: string,
      revised: string,
    ) {
      if (
        !revised ||
        modeRef.current !== "problems" ||
        !(line.tagName === "LI" || line.dataset.where === "summary")
      ) {
        return;
      }
      const where = line.dataset.where ?? "";
      const priorRules = resultRef.current.findings
        .filter(
          (f) =>
            f.detected_value &&
            (original === f.detected_value ||
              // no-metric is role-level: it belongs to every bullet in it
              (f.rule === "no-metric" && f.detected_value === where) ||
              (f.rule === "typo" && hasWord(original, f.detected_value))),
        )
        .map((f) => f.rule);
      const kind = line.dataset.where === "summary" ? "summary" : "bullet";
      lintLine(revised, kind, resultRef.current.skills_flat)
        .then((lint) => {
          feedbackRef.current.set(original, verdictFor(priorRules, lint));
          setLintTick((t) => t + 1);
        })
        .catch(() => {
          // the recheck is a bonus; a failure just means no verdict
        });
    }

    // A quick fix is an edit the user didn't have to type: same fix, same
    // re-check, same revert in the changes view.
    function applyQuickFixToLine(line: HTMLElement, fix: LineQuickFix) {
      const before = markerText(line);
      const revised = applyQuickFix(before, fix.rule, fix);
      if (!revised) return;
      const original = line.dataset.source ?? before;
      editsRef.current.addFix({
        where: line.dataset.where || "document",
        rule: fix.rule,
        original,
        revised,
      });
      recheckAfterEdit(line, original, revised);
    }

    function beginEdit(line: HTMLElement) {
      activeEditRef.current?.finish(true);
      // add slots ("+ phone") start empty: the placeholder is a prompt,
      // not content
      const isAdd = line.classList.contains("add-slot");
      // edit the marker form, so bold already on the line survives a second
      // edit instead of being flattened by plaintext-only. Backing out
      // restores the rendered markup, markers and all, from this snapshot.
      const beforeHtml = line.innerHTML;
      const before = markerText(line);
      line.textContent = isAdd ? "" : before;
      line.setAttribute("contenteditable", "plaintext-only");
      if (!line.isContentEditable) line.setAttribute("contenteditable", "true");

      const finish = (commit: boolean) => {
        if (activeEditRef.current?.el === line) activeEditRef.current = null;
        line.removeEventListener("blur", onBlur);
        line.removeEventListener("keydown", onKey);
        document.removeEventListener("selectionchange", onSelectionChange);
        line.removeAttribute("contenteditable");
        hideBar();
        const revised = (line.textContent ?? "").replace(/\s+/g, " ").trim();
        const unchanged = revised === before.replace(/\s+/g, " ").trim();
        // escaped, changed nothing, or backed out of an add slot: put the
        // line back. Clearing real text is a delete, and that does commit.
        if (!commit || unchanged || (isAdd && !revised)) {
          line.innerHTML = beforeHtml;
          return;
        }
        const original = line.dataset.source ?? before;
        // clearing a field the user had ADDED just undoes the addition: the
        // CV never had it, so it has nothing to report as removed
        if (!revised && original.startsWith("__add-")) {
          const added = editsRef.current.fixes.find(
            (f) => f.original === original,
          );
          if (added) editsRef.current.revertFix(added);
          return;
        }
        editsRef.current.addFix({
          where: line.dataset.where || "document",
          rule: isAdd ? "added" : revised ? "edited" : "deleted",
          original,
          revised,
        });
        if (!isAdd) recheckAfterEdit(line, original, revised);
      };
      const onBlur = () => finish(true);
      // the bold popup follows the selection, so it appears the moment
      // there is something to bold and goes away when there isn't
      const onSelectionChange = () => placeBoldBar(barRef.current, root, line);
      const onKey = (event: KeyboardEvent) => {
        if (event.key === "Enter") {
          event.preventDefault();
          finish(true);
          line.blur();
        } else if (event.key === "Escape") {
          event.preventDefault();
          finish(false);
          line.blur();
        } else if ((event.metaKey || event.ctrlKey) && event.key === "b") {
          // plaintext-only kills the browser's own bold command, which is
          // the point: ours edits the text, so it survives as a fix
          event.preventDefault();
          toggleBold(root, line);
          // the markers moved the words, so the popup follows them
          placeBoldBar(barRef.current, root, line);
        }
      };
      activeEditRef.current = { el: line, finish };
      line.addEventListener("blur", onBlur);
      line.addEventListener("keydown", onKey);
      line.focus();
      document.addEventListener("selectionchange", onSelectionChange);
    }

    // One click handler for everything the document can do, by what was
    // clicked. Wired once: it outlives each projection.
    function onClick(event: Event) {
      const target = event.target as Element | null;
      const hit = (selector: string) =>
        target?.closest?.(selector) as HTMLElement | null;

      // problems view: dismiss a finding you can't act on
      const ignoreBtn = hit("[data-ignore]");
      if (ignoreBtn) {
        event.preventDefault();
        const keys = ignoreBtn.getAttribute("data-ignore") ?? "";
        for (const key of keys.split(KEY_SEPARATOR).filter(Boolean)) {
          editsRef.current.toggleIgnored(key);
        }
        hideTip();
        return;
      }
      // problems view: one-click fix for a problem with one right answer
      const quickBtn = hit("[data-quick]");
      if (quickBtn) {
        event.preventDefault();
        const line = tipLineRef.current;
        const quick: LineQuickFix[] = JSON.parse(
          line?.dataset.probQuick ?? "[]",
        );
        const fix = quick[Number(quickBtn.getAttribute("data-quick"))];
        if (line && fix) applyQuickFixToLine(line, fix);
        hideTip();
        return;
      }
      // problems view: tell us the check misfired. The rule ids and the
      // reader only, never the line.
      const flagBtn = hit("[data-flag]");
      if (flagBtn) {
        event.preventDefault();
        const reader = resultRef.current.reader;
        for (const rule of (flagBtn.getAttribute("data-flag") ?? "").split(
          ",",
        )) {
          if (rule) flagFinding(rule, reader).catch(() => {});
        }
        flagBtn.textContent = "thanks";
        flagBtn.setAttribute("disabled", "");
        setTimeout(hideTip, 800);
        return;
      }
      // problems view: "add phone" opens the empty slot for typing
      if (hit("[data-add]")) {
        event.preventDefault();
        hideTip();
        const slot = tipLineRef.current;
        if (slot) beginEdit(slot);
        return;
      }
      // diff view: inline revert buttons on changed lines
      const revertBtn = hit("[data-revert]");
      if (revertBtn) {
        event.preventDefault();
        const original = revertBtn.getAttribute("data-revert");
        const fix = editsRef.current.fixes.find((f) => f.original === original);
        if (fix) editsRef.current.revertFix(fix);
        return;
      }
      // section move controls come first: they sit inside the heading
      const mover = hit("[data-move]");
      if (mover) {
        event.preventDefault();
        const key = mover.dataset.section;
        const order = [...(previewRef.current?.sections ?? [])];
        const at = key ? order.indexOf(key) : -1;
        const to = mover.dataset.move === "up" ? at - 1 : at + 1;
        if (at < 0 || to < 0 || to >= order.length) return;
        [order[at], order[to]] = [order[to], order[at]];
        editsRef.current.reorderSections(order);
        return;
      }
      // links in the document must never navigate the report away
      if (hit("a")) {
        event.preventDefault();
        return;
      }
      const line = hit("[data-source]");
      if (line && !line.isContentEditable) beginEdit(line);
    }

    /* Diagnostic tooltips: one floating element, shown for whichever
       flagged line the pointer is over. Hovering the tooltip itself keeps
       it open so its buttons are reachable. */
    function showTip(line: HTMLElement) {
      const tip = tipRef.current;
      const sheet = tip?.parentElement;
      if (!tip || !sheet) return;
      fillTooltip(tip, line);
      tipLineRef.current = line;
      const zoom = parseFloat(sheet.style.zoom) || 1;
      const lineBox = line.getBoundingClientRect();
      const sheetBox = sheet.getBoundingClientRect();
      tip.style.display = "block";
      tip.style.top = `${(lineBox.bottom - sheetBox.top) / zoom + 3}px`;
      tip.style.left = `${Math.max(0, (lineBox.left - sheetBox.left) / zoom)}px`;
    }
    showTipRef.current = showTip;

    /* The tooltip has buttons, so it stays open while the pointer is on
       the flagged text or on the tooltip, and closes a moment after it
       leaves both: crossing the small gap between them must not close it.
       A button inside it closes it at once. */
    function cancelHide() {
      if (hideTimerRef.current) clearTimeout(hideTimerRef.current);
      hideTimerRef.current = null;
    }
    function hideSoon() {
      cancelHide();
      hideTimerRef.current = setTimeout(hideTip, TIP_GRACE_MS);
    }

    function onMouseOver(event: Event) {
      const target = event.target as Element | null;
      if (!tipRef.current) return;
      if (target?.closest?.(".prob-tip")) {
        cancelHide();
        return;
      }
      const line = target?.closest?.("[data-prob-msg]") as HTMLElement | null;
      if (line) {
        cancelHide();
        if (
          tipLineRef.current !== line ||
          tipRef.current.style.display !== "block"
        ) {
          showTip(line);
        }
      } else {
        hideSoon();
      }
    }

    if (!editWiredRef.current) {
      editWiredRef.current = true;
      root.addEventListener("click", onClick);
      root.addEventListener("mouseover", onMouseOver);
      // leaving the document altogether
      host.addEventListener("mouseleave", hideSoon);
    }

    focusPendingRef.current = () => {
      const want = pendingFocusRef.current;
      if (!want || mode === "diff" || mode === "text") return;
      pendingFocusRef.current = null;
      const line = Array.from(
        root.querySelectorAll<HTMLElement>("[data-source]"),
      ).find(
        (el) =>
          el.dataset.source === want.source &&
          (el.dataset.where || "document") === want.where,
      );
      if (!line) return;
      beginEdit(line);
      line.scrollIntoView({ block: "center" });
    };

    const doc = new DOMParser().parseFromString(preview.html, "text/html");
    const style = doc.querySelector("style")?.textContent ?? "";
    let extraCss = "";
    if (mode === "diff") {
      transformToDiff(doc, deletions);
      extraCss = DIFF_CSS;
    } else if (mode === "problems") {
      const notes = transformToProblems(
        doc,
        findings,
        result.score?.advisories ?? [],
        feedbackRef.current,
        ignored,
      );
      // set only on a real change: this runs inside the projection effect
      setOffPageNotes((prev) =>
        prev.join("\n") === notes.join("\n") ? prev : notes,
      );
      extraCss = PROBLEMS_CSS;
    }
    root.innerHTML = `<style>${style}${extraCss}${HIGHLIGHT_CSS}</style><div class="sheet">${doc.body.innerHTML}</div>`;
    if (mode === "problems") {
      const [top] = byPriority([
        ...root.querySelectorAll<HTMLElement>("[data-prob-msg]"),
      ]);
      const message = top ? firstMessage(top) : null;
      setStartWith((prev) => (prev === message ? prev : message));
    }
    const sheet = root.querySelector(".sheet") as HTMLElement;

    tipRef.current = null;
    if (mode === "problems") {
      const tip = document.createElement("div");
      tip.className = "prob-tip";
      sheet.appendChild(tip);
      tipRef.current = tip;
    }

    // The editing toolbar, one per rendered document. It floats over the
    // line being edited rather than living inside it, so its markup can
    // never land in the fix text.
    barRef.current = null;
    if (mode !== "diff") {
      const bar = document.createElement("div");
      bar.className = "edit-bar";
      const bold = document.createElement("button");
      bold.type = "button";
      bold.textContent = "B";
      bold.setAttribute("aria-label", "Bold the selection");
      bar.append(bold);
      // mousedown, not click, and default-prevented: the line must keep
      // focus and its selection, or there would be nothing to bold
      bold.addEventListener("mousedown", (event) => {
        event.preventDefault();
        const editing = activeEditRef.current?.el;
        if (!editing) return;
        toggleBold(root, editing);
        placeBoldBar(bar, root, editing);
      });
      sheet.appendChild(bar);
      barRef.current = bar;
    }

    // How many pages the download has is WeasyPrint's answer, not something
    // to re-derive here: a sheet of paper is at least one page tall by
    // design, so measuring the sheet marked a page 2 on every CV. Only a
    // document that really paginates gets an edge.
    if (mode === "preview") {
      for (let page = 1; page < preview.pages; page++) {
        const edge = document.createElement("div");
        edge.className = "page-edge";
        edge.style.top = `${preview.vmargin_px + page * preview.page_content_px}px`;
        const label = document.createElement("span");
        label.textContent = `page ${page + 1}`;
        edge.appendChild(label);
        sheet.appendChild(edge);
      }
    }

    const applyZoom = () => {
      // never magnify past 100%: a wider pane centers the sheet
      // instead of blowing the type up.
      const fit = host.clientWidth / preview.sheet_width_px;
      sheet.style.zoom = String(Math.min(1, fit));
      // The pane hugs the scaled document: no dead paper under a short CV,
      // and a long one scrolls rather than ending at one page's worth of
      // height with the rest out of reach.
      const visible = Math.ceil(sheet.getBoundingClientRect().height) + 2;
      const height = `${Math.min(visible, MAX_PANE_PX)}px`;
      if (host.style.height !== height) host.style.height = height;
    };
    applyZoom();
    focusPendingRef.current();
    const observer = new ResizeObserver(applyZoom);
    observer.observe(host);
    return () => observer.disconnect();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [preview, mode, lintTick, ignored]);

  // A new projection or mode starts n / p from the top again.
  useEffect(() => {
    setNavAt(null);
  }, [preview, mode, lintTick, ignored]);

  // The next or previous flagged line, most urgent first, scrolled into
  // view with its tooltip open, as an editor's "next problem" does.
  // Returns false when there's nothing to go to.
  function goToProblem(step: 1 | -1, fromStart = false): boolean {
    const root = hostRef.current?.shadowRoot;
    if (!root) return false;
    const flagged = byPriority([
      ...root.querySelectorAll<HTMLElement>("[data-prob-msg]"),
    ]);
    if (flagged.length === 0) return false;
    const prev = fromStart ? null : navAtRef.current;
    const from = prev ? prev.at : step === 1 ? -1 : flagged.length;
    const at = (from + step + flagged.length) % flagged.length;
    const line = flagged[at];
    setNavAt({ at, of: flagged.length });
    line.scrollIntoView({ block: "center" });
    // after the scroll, so the tooltip lands under the line
    requestAnimationFrame(() => showTipRef.current?.(line));
    return true;
  }
  const goToProblemRef = useRef(goToProblem);
  goToProblemRef.current = goToProblem;

  // n / p step through the problems
  useEffect(() => {
    if (mode !== "problems") return;
    function onKeyDown(event: KeyboardEvent) {
      if ((event.key !== "n" && event.key !== "p") || isTyping(event)) return;
      if (goToProblemRef.current(event.key === "n" ? 1 : -1))
        event.preventDefault();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [mode]);

  // The job match's pointer: light up the line it's on. Runs after every
  // projection, which replaces the document the light was on.
  useEffect(() => {
    const root = hostRef.current?.shadowRoot;
    if (!root) return;
    root
      .querySelectorAll(".line-highlight")
      .forEach((el) => el.classList.remove("line-highlight"));
    if (highlight)
      lineForText(root, highlight)?.classList.add("line-highlight");
  }, [highlight, preview, mode, lintTick, ignored]);

  useEffect(() => {
    if (!focusLine) return;
    pendingFocusRef.current = focusLine;
    // the changes and plain text views can't be edited; the preview can
    setViewMode((v) => (v === "diff" || v === "text" ? "preview" : v));
    focusPendingRef.current?.();
  }, [focusLine]);

  return (
    <aside data-kbd="problems" className="mt-8 lg:mt-0 lg:flex lg:flex-col">
      <CvToolbar
        preview={preview}
        updating={updating}
        mode={mode}
        onModeChange={setViewMode}
        problemCount={visibleProblems}
        clean={findings.length === 0}
        position={navAt ? `${navAt.at + 1} of ${navAt.of}` : null}
        hasChanges={fixes.length > 0}
        ignoredCount={ignored.size}
        onRestoreIgnored={() =>
          ignored.forEach((key) => edits.toggleIgnored(key))
        }
        matchOpen={matchOpen}
        onToggleMatch={onToggleMatch}
        exporting={exporting}
        onDownload={onDownload}
      />

      {mode === "problems" && startWith && !error && (
        <p className="mb-2 text-sm text-ink-soft">
          Start with: <span className="text-ink">{startWith}</span>{" "}
          <button
            type="button"
            onClick={() => goToProblem(1, true)}
            className={inlineAction}
          >
            show me
          </button>
        </p>
      )}

      {/* The error sits above the document, never in its place: the host
          keeps its shadow root and the editing handlers wired to it. */}
      {error && (
        <p
          role="alert"
          className="mb-2 rounded-md border border-line bg-surface px-4 py-3 text-sm text-ink-soft"
        >
          {error}
        </p>
      )}
      <div
        ref={hostRef}
        role="document"
        aria-label="Preview of the PDF download"
        // Height is set from the scaled document (see applyZoom); this is
        // the pre-paint placeholder. The stable scrollbar gutter keeps the
        // width fixed, so a scrollbar appearing can't re-trigger the fit.
        className={`h-[60vh] w-full overflow-y-auto overflow-x-hidden rounded-md border border-line bg-elevated [scrollbar-gutter:stable] lg:h-[1125px] ${(error && !preview) || mode === "text" ? "hidden" : ""}`}
      />

      {mode === "text" && <PlainText result={result} />}
      {mode === "problems" && <OffPageNotes notes={offPageNotes} />}
    </aside>
  );
}

/* The text the reader pulled from the file, as an AI screener would get
   it before judging anything: joined bullets and lost lines show here. */
function PlainText({ result }: { result: ParseResponse }) {
  const data = (result.raw.data ?? {}) as { rawText?: unknown };
  const text = typeof data.rawText === "string" ? data.rawText.trim() : "";
  const reader = result.reader === "own" ? "our backup reader" : "Affinda";
  return (
    <div>
      <p className="mb-2 text-sm text-ink-soft">
        The text {reader} pulled from your file. AI screeners read text like
        this, not your layout.
      </p>
      <pre className="h-[60vh] w-full overflow-auto whitespace-pre-wrap rounded-md border border-line bg-elevated p-4 font-mono text-xs leading-relaxed text-ink lg:h-[1125px]">
        {text || "No text came back from the reader."}
      </pre>
    </div>
  );
}

/* Problems that have no line to sit under (a missing section, an advisory
   about the whole CV). Closing remembers the text it closed, so a
   different set of notes comes back rather than staying hidden. */
function OffPageNotes({ notes }: { notes: string[] }) {
  const [dismissed, setDismissed] = useState("");
  const text = notes.join("\n");
  if (notes.length === 0 || dismissed === text) return null;
  return (
    <div className="mt-3 flex items-start gap-3 rounded-md border border-warn/40 bg-warn/10 px-4 py-3">
      <ul className="min-w-0 flex-1 space-y-1">
        {notes.map((note) => (
          <li key={note} className="text-sm leading-relaxed text-ink-soft">
            {note}
          </li>
        ))}
      </ul>
      <button
        onClick={() => setDismissed(text)}
        aria-label="Dismiss these notes"
        className={quietAction}
      >
        close
      </button>
    </div>
  );
}

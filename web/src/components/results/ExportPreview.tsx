"use client";

import { useEffect, useRef, useState } from "react";
import {
  ApiError,
  findingKey,
  lintLine,
  previewCV,
  type ApprovedFix,
  type Finding,
  type LineLintResponse,
  type ParseResponse,
  type PreviewResponse,
} from "@/lib/api";

/* The preview is the product's main surface: the same document the
   download is built from, at the same fit step, rendered at true A4 width
   and zoomed to the pane. Three modes:

   - preview: the clean document. Lines are directly editable (click,
     type, Enter or click away to save; Escape cancels), headings move
     sections, missing contact fields show add slots.
   - problems: every finding annotated in place, on the line it concerns;
     what didn't fit a line lands in end notes. Rewriting a flagged line
     re-runs the deterministic rules on it and answers "is it better now?"
     right under the line.
   - diff: GitHub-PR-style review of every change, with inline revert.

   A saved edit becomes a fix like any other, keyed on the line's pre-fix
   original (data-source, set server side), so editing an already-revised
   line replaces its fix instead of stacking. Empty edits are rejected;
   deleting content is not a side effect we allow.

   The document renders in a shadow root, not an iframe: same style
   isolation, but it paints and scrolls like normal content. All CV content
   is escaped server side (test-pinned), innerHTML never executes script
   elements, and typed text travels as data for the server to escape. */

const quietAction =
  "shrink-0 font-mono text-xs text-ink-faint transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent";

const CHIP = "shrink-0 rounded-sm border px-1.5 py-0.5 font-mono text-xs";

/* GitHub-PR-style diff, in the CV's own layout: changed lines show the
   original struck through in red above the replacement in green, with the
   bullet marker swapped for a -/+ gutter. Built by transforming the same
   preview document, so it can never disagree with what downloads. */
const DIFF_CSS = `
  li.diff-add::before { content: "+"; color: #5e8c5a; }
  li.diff-del::before { content: "−"; color: #c25450; }
  .diff-add { background: #e9f0e5; }
  .diff-del { background: #f8e6e5; color: #8f4c48; text-decoration: line-through; }
  p.diff-add, p.diff-del { position: relative; padding-left: 4.2mm; }
  p.diff-add::before { content: "+"; position: absolute; left: 0.8mm; color: #5e8c5a; }
  p.diff-del::before { content: "−"; position: absolute; left: 0.8mm; color: #c25450; }
  .diff-del-inline { background: #f8e6e5; color: #8f4c48; text-decoration: line-through; border-radius: 2px; padding: 0 3px; margin-right: 4px; }
  .diff-add-inline { background: #e9f0e5; border-radius: 2px; padding: 0 3px; }
  .diff-revert { margin-left: 6px; padding: 0 5px; border: 1px solid #ddd8d1; border-radius: 3px; background: #ffffff; font-family: "Liberation Sans", Arial, sans-serif; font-size: 8.5px; color: #55504a; cursor: pointer; vertical-align: middle; }
  .diff-revert:hover { color: #c25450; border-color: #c25450; }
`;

function transformToDiff(doc: Document) {
  // review mode: no section controls, no add slots, no editing handles
  doc.querySelectorAll(".sec-controls, .add-slot").forEach((el) => el.remove());
  doc
    .querySelectorAll<HTMLElement>(".fixed-mark[data-source]")
    .forEach((el) => {
      const original = el.dataset.source ?? "";
      const isAdd = original.startsWith("__add-");
      const cleanOriginal = original.replace(/\s+/g, " ").trim();
      const revert = doc.createElement("button");
      revert.type = "button";
      revert.className = "diff-revert";
      revert.setAttribute("data-revert", original);
      revert.textContent = "revert";
      if (el.tagName === "LI" || el.tagName === "P") {
        el.classList.add("diff-add");
        if (!isAdd) {
          const del = doc.createElement(el.tagName.toLowerCase());
          del.className = "diff-del";
          del.textContent = cleanOriginal;
          el.before(del);
        }
        el.appendChild(revert);
      } else {
        el.classList.add("diff-add-inline");
        if (!isAdd) {
          const del = doc.createElement("span");
          del.className = "diff-del-inline";
          del.textContent = cleanOriginal;
          el.before(del);
        }
        el.after(revert);
      }
    });
  doc
    .querySelectorAll("[data-source]")
    .forEach((el) => el.removeAttribute("data-source"));
}

// findingKey() is pipe-delimited, so a line carrying several findings needs
// a separator that can't appear inside a key.
const KEY_SEPARATOR = "\u001f";

/* Problems mode, editor-style: the offending text gets a wavy underline in
   its severity colour, hovering it opens a diagnostic tooltip with the
   message and the rule id, and clicking it opens the line for editing.
   Findings with no line to sit under become end notes. The tooltip is a
   single floating element positioned by script, never a child of an
   editable line — nesting it would put tooltip text inside the fix. */
const PROBLEMS_CSS = `
  [data-prob-msg] {
    text-decoration: underline wavy var(--prob-color);
    text-decoration-skip-ink: none;
    text-underline-offset: 3px;
    cursor: text;
  }
  .prob-error { --prob-color: #c25450; }
  .prob-warning { --prob-color: #c9821e; }
  .prob-info { --prob-color: #5a7a8c; }
  .prob-tip {
    position: absolute;
    z-index: 50;
    display: none;
    max-width: 320px;
    padding: 7px 10px;
    border: 1px solid #ddd8d1;
    border-radius: 4px;
    background: #ffffff;
    box-shadow: 0 6px 18px rgba(28, 26, 24, 0.12);
    font-family: "Liberation Sans", Arial, sans-serif;
    font-size: 8.5pt;
    line-height: 1.45;
    color: #1c1a18;
  }
  .prob-tip .tip-rule { color: #98928a; white-space: nowrap; }
  .prob-tip .tip-actions { margin-top: 5px; display: flex; gap: 10px; }
  .prob-tip button {
    padding: 1px 6px;
    border: 1px solid #ddd8d1;
    border-radius: 3px;
    background: #ffffff;
    font-family: "Liberation Sans", Arial, sans-serif;
    font-size: 8pt;
    color: #55504a;
    cursor: pointer;
  }
  .prob-tip button:hover { color: #c9821e; border-color: #c9821e; }
  .verdict {
    display: block;
    margin: 3px 0 5px;
    padding: 4px 9px;
    border: 1px solid rgba(201, 130, 30, 0.5);
    border-radius: 4px;
    background: #fdf6ea;
    font-family: "Liberation Sans", Arial, sans-serif;
    font-size: 8.5pt;
    line-height: 1.4;
    color: #55504a;
  }
  li.verdict { list-style: none; }
  li.verdict::before { content: none; }
  .end-notes { margin-top: 16px; border-top: 1px dashed #a89f94; padding-top: 8px; }
  .end-notes .en-title { font-family: "Liberation Sans", Arial, sans-serif; font-weight: bold; font-size: 8.5pt; letter-spacing: 0.5px; color: #55504a; margin: 0 0 4px; }
  .end-notes p.en-item { font-family: "Liberation Sans", Arial, sans-serif; font-size: 8.5pt; line-height: 1.45; color: #55504a; margin-top: 3px; }
`;

/* Verdicts answer an action the user just took, so unlike findings they are
   visible without hovering. Inside a list they must be list items. */
function attachVerdict(doc: Document, target: HTMLElement, text: string) {
  const tag = target.parentElement?.tagName === "UL" ? "li" : "div";
  const note = doc.createElement(tag);
  note.className = "verdict";
  note.textContent = text;
  target.after(note);
}

function transformToProblems(
  doc: Document,
  findings: Finding[],
  advisories: string[],
  feedback: Map<string, string>,
  ignored: Set<string>,
) {
  const lines = [...doc.querySelectorAll<HTMLElement>("[data-source]")];

  const lineFor = (finding: Finding): HTMLElement | null => {
    if (finding.detected_value) {
      const bySlice = lines.find(
        (el) =>
          (el.dataset.source ?? "").slice(0, 60) === finding.detected_value,
      );
      if (bySlice) return bySlice;
    }
    if (finding.field_path === "summary") {
      return doc.querySelector<HTMLElement>('[data-where="summary"]');
    }
    const misread = finding.message.match(/^"(.+?)" was read as/);
    if (misread) {
      const token = misread[1].replace(/[,.]\s*$/, "");
      const holder = lines.find((el) => el.textContent?.includes(token));
      if (holder) return holder;
    }
    if (finding.field_path.startsWith("contact")) {
      return doc.querySelector<HTMLElement>(".contact");
    }
    if (finding.field_path.startsWith("skills")) {
      const skillLines = doc.querySelectorAll<HTMLElement>(
        ".skills [data-source]",
      );
      return skillLines[skillLines.length - 1] ?? null;
    }
    return null;
  };

  const worst = (a: string, b: string) => {
    const rank = { error: 3, warning: 2, info: 1 } as Record<string, number>;
    return (rank[b] ?? 0) > (rank[a] ?? 0) ? b : a;
  };

  const endNotes: string[] = [];
  for (const finding of findings) {
    if (ignored.has(findingKey(finding))) continue;
    const target = lineFor(finding);
    if (!target) {
      endNotes.push(finding.message);
      continue;
    }
    // an inline span can host the squiggle, but a rewritten line's verdict
    // supersedes its parse-time findings
    const source = target.dataset?.source;
    if (source && feedback.has(source)) continue;

    // several findings can land on one line: the squiggle takes the worst
    // severity and the tooltip lists them all
    const existing = target.dataset.probMsg;
    target.dataset.probMsg = existing
      ? `${existing}\n${finding.message}`
      : finding.message;
    const rule = finding.rule ?? "parse";
    const rules = target.dataset.probRule;
    target.dataset.probRule = rules ? `${rules},${rule}` : rule;
    const keys = target.dataset.probKey;
    target.dataset.probKey = keys
      ? `${keys}${KEY_SEPARATOR}${findingKey(finding)}`
      : findingKey(finding);
    const severity = target.dataset.probSeverity
      ? worst(target.dataset.probSeverity, finding.severity)
      : finding.severity;
    target.dataset.probSeverity = severity;
    target.classList.remove("prob-error", "prob-warning", "prob-info");
    target.classList.add(`prob-${severity}`);
  }

  for (const [source, verdict] of feedback) {
    const line = lines.find((el) => el.dataset.source === source);
    if (line) attachVerdict(doc, line, verdict);
  }

  for (const advisory of advisories) endNotes.push(advisory);
  if (endNotes.length > 0) {
    const block = doc.createElement("div");
    block.className = "end-notes";
    const title = doc.createElement("p");
    title.className = "en-title";
    title.textContent = "NOT ON A LINE";
    block.appendChild(title);
    for (const text of endNotes) {
      const item = doc.createElement("p");
      item.className = "en-item";
      item.textContent = text;
      block.appendChild(item);
    }
    doc.body.appendChild(block);
  }
}

/* "Is it better now?" — composed from what the line's parse-time rules
   said versus what the re-run says about the rewrite. */
function verdictFor(priorRules: string[], lint: LineLintResponse): string {
  const resolved = priorRules.filter(
    (rule) => !lint.hits.some((hit) => hit.rule === rule),
  );
  const wantsMetric = priorRules.some((rule) =>
    ["no-metric", "vague-claim", "responsibility-phrasing"].includes(rule),
  );
  if (lint.hits.length === 0) {
    if (wantsMetric && !lint.has_metric) {
      return "Better. Still no number in it.";
    }
    return "Looks good now.";
  }
  const still = lint.hits.map((hit) => hit.message).join(" ");
  return resolved.length > 0 ? `Better. Still: ${still}` : still;
}

/* The three views are the core of the tool, so the switch reads as the
   primary control: colour-coded per mode (the same colours the annotations
   and diff use), tinted and underlined when active. */
const MODES = [
  {
    id: "preview" as const,
    label: "preview",
    dot: "bg-info",
    on: "bg-info/10 text-info border-info",
  },
  {
    id: "problems" as const,
    label: "problems",
    dot: "bg-warn",
    on: "bg-warn/10 text-warn border-warn",
  },
  {
    id: "diff" as const,
    label: "diff",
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
  mode: string;
  problemCount: number;
  hasChanges: boolean;
  onChange: (mode: "preview" | "problems" | "diff") => void;
}) {
  return (
    <div
      role="tablist"
      aria-label="Preview mode"
      className="flex shrink-0 divide-x divide-line overflow-hidden rounded-md border border-line-strong"
    >
      {MODES.map(({ id, label, dot, on }) => {
        const active = mode === id;
        const disabled = id === "diff" && !hasChanges;
        return (
          <button
            key={id}
            role="tab"
            aria-selected={active}
            disabled={disabled}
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

export function ExportPreview({
  result,
  fixes,
  sectionOrder,
  ignored,
  exporting,
  onDownload,
  onRevert,
  onEdit,
  onReorder,
  onToggleIgnore,
}: {
  result: ParseResponse;
  fixes: ApprovedFix[];
  sectionOrder: string[];
  ignored: Set<string>;
  exporting: boolean;
  onDownload: () => void;
  onRevert: (fix: ApprovedFix) => void;
  onEdit: (fix: ApprovedFix) => void;
  onReorder: (order: string[]) => void;
  onToggleIgnore: (key: string) => void;
}) {
  const [preview, setPreview] = useState<PreviewResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [updating, setUpdating] = useState(false);
  const [viewMode, setViewMode] = useState<"preview" | "problems" | "diff">(
    "preview",
  );
  // rewrites re-checked this session, keyed by the line's original text;
  // bumping the tick re-projects the document with fresh verdicts
  const feedbackRef = useRef<Map<string, string>>(new Map());
  const [lintTick, setLintTick] = useState(0);
  // no changes left = nothing to diff
  const mode = viewMode === "diff" && fixes.length === 0 ? "preview" : viewMode;
  const visibleProblems = result.findings.filter(
    (f) => !ignored.has(findingKey(f)),
  ).length;
  const hostRef = useRef<HTMLDivElement>(null);
  // Stable handles for the shadow root's one-time event wiring: the click
  // handler lives as long as the root, the callbacks can change per render.
  const onEditRef = useRef(onEdit);
  onEditRef.current = onEdit;
  const onReorderRef = useRef(onReorder);
  onReorderRef.current = onReorder;
  const onRevertRef = useRef(onRevert);
  onRevertRef.current = onRevert;
  const fixesRef = useRef(fixes);
  fixesRef.current = fixes;
  const onToggleIgnoreRef = useRef(onToggleIgnore);
  onToggleIgnoreRef.current = onToggleIgnore;
  const resultRef = useRef(result);
  resultRef.current = result;
  const modeRef = useRef(mode);
  modeRef.current = mode;
  const previewRef = useRef<PreviewResponse | null>(null);
  const editWiredRef = useRef(false);
  const tipRef = useRef<HTMLElement | null>(null);
  // The one line being edited right now: starting an edit elsewhere commits
  // it first, so an edit can never be left dangling (blur alone isn't a
  // reliable signal when the window loses focus).
  const activeEditRef = useRef<{
    el: HTMLElement;
    finish: (commit: boolean) => void;
  } | null>(null);

  // verdicts describe lines of THIS parse; a new CV starts clean
  useEffect(() => {
    feedbackRef.current = new Map();
    setViewMode("preview");
  }, [result]);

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

  // Project the server document into the shadow root (transformed for the
  // active mode), draw the page edges in unscaled A4 coordinates, then
  // zoom the sheet to the pane width (re-zoomed on divider resize).
  useEffect(() => {
    const host = hostRef.current;
    if (!host || !preview) return;
    const root = host.shadowRoot ?? host.attachShadow({ mode: "open" });

    if (!editWiredRef.current) {
      editWiredRef.current = true;
      root.addEventListener("click", (event) => {
        const target = event.target as Element | null;
        // problems view: dismiss a finding you can't act on
        const ignoreBtn = target?.closest?.(
          "[data-ignore]",
        ) as HTMLElement | null;
        if (ignoreBtn) {
          event.preventDefault();
          const keys = ignoreBtn.getAttribute("data-ignore") ?? "";
          for (const key of keys.split(KEY_SEPARATOR).filter(Boolean)) {
            onToggleIgnoreRef.current(key);
          }
          if (tipRef.current) tipRef.current.style.display = "none";
          return;
        }
        // diff view: inline revert buttons on changed lines
        const revertBtn = target?.closest?.(
          "[data-revert]",
        ) as HTMLElement | null;
        if (revertBtn) {
          event.preventDefault();
          const original = revertBtn.getAttribute("data-revert");
          const fix = fixesRef.current.find((f) => f.original === original);
          if (fix) onRevertRef.current(fix);
          return;
        }
        // section move controls come first: they sit inside the heading
        const mover = target?.closest?.("[data-move]") as HTMLElement | null;
        if (mover) {
          event.preventDefault();
          const key = mover.dataset.section;
          const order = [...(previewRef.current?.sections ?? [])];
          const at = key ? order.indexOf(key) : -1;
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

      /* Diagnostic tooltips: one floating element, shown for whichever
         flagged line the pointer is over. Hovering the tooltip itself keeps
         it open so its ignore button is reachable. */
      root.addEventListener("mouseover", (event) => {
        const tip = tipRef.current;
        const target = event.target as Element | null;
        if (!tip || target?.closest?.(".prob-tip")) return;
        const line = target?.closest?.("[data-prob-msg]") as HTMLElement | null;
        if (!line) {
          tip.style.display = "none";
          return;
        }
        const sheet = tip.parentElement;
        if (!sheet) return;
        const zoom = parseFloat((sheet as HTMLElement).style.zoom) || 1;
        const lineBox = line.getBoundingClientRect();
        const sheetBox = sheet.getBoundingClientRect();

        tip.replaceChildren();
        for (const message of (line.dataset.probMsg ?? "").split("\n")) {
          const row = document.createElement("p");
          row.style.margin = "0";
          row.textContent = message;
          tip.appendChild(row);
        }
        const rules = document.createElement("p");
        rules.className = "tip-rule";
        rules.style.margin = "3px 0 0";
        rules.textContent = `cvlinter(${line.dataset.probRule ?? "parse"})`;
        tip.appendChild(rules);

        const actions = document.createElement("div");
        actions.className = "tip-actions";
        const ignore = document.createElement("button");
        ignore.type = "button";
        ignore.setAttribute("data-ignore", line.dataset.probKey ?? "");
        ignore.textContent = "ignore";
        actions.appendChild(ignore);
        const hint = document.createElement("span");
        hint.className = "tip-rule";
        hint.textContent = "click the line to edit it";
        actions.appendChild(hint);
        tip.appendChild(actions);

        tip.style.display = "block";
        tip.style.top = `${(lineBox.bottom - sheetBox.top) / zoom + 3}px`;
        tip.style.left = `${Math.max(0, (lineBox.left - sheetBox.left) / zoom)}px`;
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
        const original = line.dataset.source ?? before;
        onEditRef.current({
          where: line.dataset.where || "document",
          rule: isAdd ? "added" : "edited",
          original,
          revised,
        });
        // the rewrite loop: re-run the deterministic rules on the new line
        // and answer under it (bullets and summary only; problems view)
        if (
          modeRef.current === "problems" &&
          !isAdd &&
          (line.tagName === "LI" || line.dataset.where === "summary")
        ) {
          const where = line.dataset.where ?? "";
          const priorRules = resultRef.current.findings
            .filter(
              (f) =>
                f.rule !== null &&
                f.detected_value &&
                (original.slice(0, 60) === f.detected_value ||
                  // no-metric is role-level: it belongs to every bullet
                  // in that role
                  (f.rule === "no-metric" && f.detected_value === where)),
            )
            .map((f) => f.rule as string);
          lintLine(revised)
            .then((lint) => {
              feedbackRef.current.set(original, verdictFor(priorRules, lint));
              setLintTick((t) => t + 1);
            })
            .catch(() => {
              // the recheck is a bonus; a failure just means no verdict
            });
        }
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
    let extraCss = "";
    if (mode === "diff") {
      transformToDiff(doc);
      extraCss = DIFF_CSS;
    } else if (mode === "problems") {
      transformToProblems(
        doc,
        result.findings,
        result.score?.advisories ?? [],
        feedbackRef.current,
        ignored,
      );
      extraCss = PROBLEMS_CSS;
    }
    root.innerHTML = `<style>${style}${extraCss}</style><div class="sheet">${doc.body.innerHTML}</div>`;
    const sheet = root.querySelector(".sheet") as HTMLElement;

    if (mode === "problems") {
      const tip = document.createElement("div");
      tip.className = "prob-tip";
      sheet.appendChild(tip);
      tipRef.current = tip;
    } else {
      tipRef.current = null;
    }

    // page edges only make sense for the real document flow
    if (mode === "preview") {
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
    }

    const applyZoom = () => {
      // never magnify past 100%: a wider pane centers the sheet
      // instead of blowing the type up.
      const fit = host.clientWidth / preview.sheet_width_px;
      sheet.style.zoom = String(Math.min(1, fit));
    };
    applyZoom();
    const observer = new ResizeObserver(applyZoom);
    observer.observe(host);
    return () => observer.disconnect();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [preview, mode, lintTick, ignored]);

  return (
    <aside className="mt-8 lg:mt-0 lg:flex lg:flex-col">
      {/* One toolbar row: identity and page fit left, the mode switch and
          the action right. The affordance hint sits under it and only
          while nothing has been changed yet. */}
      {/* The pane is a full page tall, so the controls stick while the
          document scrolls past them. */}
      <div className="mb-3 shrink-0 lg:sticky lg:top-0 lg:z-20 lg:bg-base lg:pb-3 lg:pt-4">
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
          <div className="flex min-w-0 items-center gap-2">
            <h3 className="font-mono text-xs uppercase tracking-[0.02em] text-ink-faint">
              Preview
            </h3>
            <StatusChip preview={preview} updating={updating} />
          </div>
          <div className="flex shrink-0 items-center gap-3">
            {mode === "problems" && ignored.size > 0 && (
              <button
                onClick={() => ignored.forEach((key) => onToggleIgnore(key))}
                className={quietAction}
              >
                {ignored.size} ignored · restore
              </button>
            )}
            <ModeSwitch
              mode={mode}
              problemCount={visibleProblems}
              hasChanges={fixes.length > 0}
              onChange={setViewMode}
            />
            <button
              onClick={onDownload}
              disabled={exporting}
              className="shrink-0 rounded-md border border-accent px-4 py-2 font-mono text-sm font-medium text-accent transition-colors duration-120 ease-out hover:bg-accent/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base disabled:pointer-events-none disabled:opacity-50"
            >
              {exporting ? "rendering…" : "download"}
            </button>
          </div>
        </div>
        {preview &&
          !updating &&
          fixes.length === 0 &&
          sectionOrder.length === 0 && (
            <p className="mt-2 font-mono text-xs tracking-[0.02em] text-ink-faint">
              click any line to edit it · hover a heading to move a section
            </p>
          )}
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
          // A4 at 96dpi is 1123px; +2px for the pane's own borders, so a
          // one-page CV fits exactly and no scrollbar appears.
          className="h-[80vh] w-full overflow-y-auto overflow-x-hidden rounded-md border border-line bg-elevated lg:h-[1125px]"
        />
      )}
    </aside>
  );
}

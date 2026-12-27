"use client";

import { useEffect, useRef, useState } from "react";
import {
  ApiError,
  findingKey,
  lintLine,
  previewCV,
  type ApprovedFix,
  type BulletOrder,
  type Finding,
  type QuickFix,
  type LineLintResponse,
  type ParseResponse,
  type PreviewResponse,
} from "@/lib/api";

// A line of the document, as fixes key it: the entry it sits under and its
// original text.
export interface LineRef {
  where: string;
  source: string;
}

/* The preview is the product's main surface: the same document the
   download is built from, at the same fit step, rendered at true A4 width
   and zoomed to the pane. Three modes:

   - preview: the clean document. Lines are directly editable (click,
     type, Enter or click away to save; Escape cancels), headings move
     sections, missing contact fields show add slots.
   - problems: every finding annotated in place, on the line it concerns;
     what has no line lands in a dismissible strip under the pane, never in
     the document. Rewriting a flagged line re-runs the deterministic rules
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

const quietAction =
  "shrink-0 font-mono text-xs text-ink-faint transition-colors duration-120 ease-out hover:text-ink-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent";

const CHIP = "shrink-0 rounded-sm border px-1.5 py-0.5 font-mono text-xs";

// A4 at 96dpi is 1123px; +2 for the pane's borders. The pane grows with the
// document up to this, then scrolls, so one page is never taller than a page.
const MAX_PANE_PX = 1125;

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
  .diff-removed { margin-top: 16px; border-top: 1px dashed #a89f94; padding-top: 8px; }
  .diff-removed .dr-title { font-family: "Liberation Sans", Arial, sans-serif; font-weight: bold; font-size: 8.5pt; letter-spacing: 0.5px; color: #55504a; margin: 0 0 4px; }
`;

/* Deleted lines have no place left in the document, so the review lists them
   at the end. Same struck-through treatment and same revert button, which is
   the only way back once the line is gone from the page. */
function appendRemoved(doc: Document, deletions: ApprovedFix[]) {
  if (deletions.length === 0) return;
  const block = doc.createElement("div");
  block.className = "diff-removed";
  const title = doc.createElement("p");
  title.className = "dr-title";
  title.textContent = "REMOVED";
  block.appendChild(title);
  for (const fix of deletions) {
    const row = doc.createElement("p");
    row.className = "diff-del";
    row.textContent = fix.original.replace(/\s+/g, " ").trim();
    const revert = doc.createElement("button");
    revert.type = "button";
    revert.className = "diff-revert";
    revert.setAttribute("data-revert", fix.original);
    revert.textContent = "revert";
    row.appendChild(revert);
    block.appendChild(row);
  }
  doc.body.appendChild(block);
}

function transformToDiff(doc: Document, deletions: ApprovedFix[]) {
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
  appendRemoved(doc, deletions);
}

// findingKey() is pipe-delimited, so a line carrying several findings needs
// a separator that can't appear inside a key.
const KEY_SEPARATOR = "\u001f";

/* Bold, the only formatting the editor offers. It travels as **markers** in
   the fix text, never as HTML: the editor stays plaintext-only (so nothing
   pasted can carry markup) and the server escapes the text before turning
   the markers into <strong>. You see the markers while typing and real bold
   the moment the line is saved, the way editing markdown works.

   MARKER must match BOLD_MARKER in api/app/services/export_pdf.py. */
const MARKER = "**";

/* The line's text with its bold turned back into markers, so reopening a
   line for editing shows what the fix actually holds. Only bold the user
   asked for carries the class; the skills section's inferred category label
   is left alone. */
function markerText(line: HTMLElement): string {
  let text = "";
  for (const node of line.childNodes) {
    const content = node.textContent ?? "";
    const element = node instanceof HTMLElement ? node : null;
    text +=
      element?.tagName === "STRONG" && element.classList.contains("bold")
        ? MARKER + content + MARKER
        : content;
  }
  return text;
}

/** The character offset of a position inside a line's text. */
function offsetOf(line: HTMLElement, node: Node, nodeOffset: number): number {
  if (node === line) {
    return nodeOffset === 0 ? 0 : (line.textContent ?? "").length;
  }
  let offset = 0;
  const walker = document.createTreeWalker(line, NodeFilter.SHOW_TEXT);
  let current = walker.nextNode();
  while (current) {
    if (current === node) return offset + nodeOffset;
    offset += (current.textContent ?? "").length;
    current = walker.nextNode();
  }
  return offset;
}

/* Wraps the selection in markers, or takes them off when they're already
   there, whether the selection includes them ("**Senior**") or sits inside
   them (just the word selected). With nothing selected it toggles the whole
   line, which is what a bare Cmd+B on a skills label or a role title should
   do. */
/* Chromium exposes ShadowRoot.getSelection; Firefox reports shadow nodes on
   the document selection instead. */
function selectionIn(root: ShadowRoot): Selection | null {
  const scoped = (
    root as ShadowRoot & { getSelection?: () => Selection | null }
  ).getSelection;
  return scoped ? scoped.call(root) : getSelection();
}

function toggleBold(root: ShadowRoot, line: HTMLElement) {
  const text = line.textContent ?? "";
  const selection = selectionIn(root);
  const range =
    selection && selection.rangeCount > 0 ? selection.getRangeAt(0) : null;
  let start = 0;
  let end = text.length;
  if (
    range &&
    !range.collapsed &&
    line.contains(range.startContainer) &&
    line.contains(range.endContainer)
  ) {
    start = offsetOf(line, range.startContainer, range.startOffset);
    end = offsetOf(line, range.endContainer, range.endOffset);
  }
  const before = text.slice(0, start);
  const middle = text.slice(start, end);
  const after = text.slice(end);
  if (!middle.trim()) return;

  // Markers never nest: a selection that already carries bold anywhere
  // inside it comes off, which is also what makes a bare toggle on a
  // partly-bolded line mean "clear the bold" instead of mangling it.
  const bare = middle.split(MARKER).join("");
  let next: string;
  let marked: string;
  if (bare !== middle) {
    marked = bare;
    next = before + marked + after;
  } else if (before.endsWith(MARKER) && after.startsWith(MARKER)) {
    marked = middle;
    next =
      before.slice(0, -MARKER.length) + middle + after.slice(MARKER.length);
    start -= MARKER.length;
  } else {
    marked = MARKER + middle + MARKER;
    next = before + marked + after;
  }
  line.textContent = next;

  // keep the same words selected, so pressing it again undoes it
  const textNode = line.firstChild;
  if (!selection || !textNode) return;
  const restored = document.createRange();
  restored.setStart(textNode, start);
  restored.setEnd(textNode, start + marked.length);
  selection.removeAllRanges();
  selection.addRange(restored);
}

/* Problems mode, editor-style: the offending text gets a wavy underline in
   its severity colour, hovering it opens a diagnostic tooltip with the
   message and the rule id, and clicking it opens the line for editing.
   The tooltip is a single floating element positioned by script, never a
   child of an editable line — nesting it would put tooltip text inside the
   fix. */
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
  .prob-tip .tip-good {
    margin: 5px 0 0;
    padding-top: 5px;
    border-top: 1px solid #eee9e3;
    color: #4a6b47;
  }
  .prob-tip .tip-actions { margin-top: 5px; display: flex; gap: 10px; }
  .prob-tip button.tip-quick { border-color: #4a6b47; color: #4a6b47; }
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

/* Annotates the document in place and returns the notes that had no line to
   sit under (a missing phone number, an advisory about the whole CV). Those
   are the tool talking, not the CV, so they never get drawn into the page. */
// A typo finding names the word, not the line (the word can sit in any
// section). Matched against a line's original text, so a line the user has
// since corrected still carries its finding and its verdict.
function hasWord(text: string, word: string): boolean {
  return new RegExp(`(^|[^A-Za-z])${word}([^A-Za-z]|$)`).test(text);
}

/* A quick fix applied to a line's text, or null if it doesn't apply there
   (the word isn't on this line, or the line no longer starts with "I").
   A typo swaps the whole word everywhere on the line; anything else
   replaces the line's start. */
function applyQuickFix(
  text: string,
  rule: string,
  fix: QuickFix,
): string | null {
  if (rule === "typo") {
    // every copy of the word on this line, never a longer word containing it
    const word = new RegExp(`(^|[^A-Za-z])${fix.find}(?=[^A-Za-z]|$)`, "g");
    const fixed = text.replace(
      word,
      (_, before: string) => before + fix.replace,
    );
    return fixed === text ? null : fixed;
  }
  return text.startsWith(fix.find)
    ? fix.replace + text.slice(fix.find.length)
    : null;
}

type LineQuickFix = QuickFix & { rule: string };

// A line-start quick fix (a leading "I") is done once the user's version of
// that line no longer starts that way, by the button or by hand.
function leadingFixResolved(finding: Finding, fixes: ApprovedFix[]): boolean {
  const quick = finding.quick_fix;
  if (!quick || finding.rule === "typo") return false;
  return fixes.some(
    (f) =>
      f.revised &&
      f.original.slice(0, 60) === finding.detected_value &&
      (finding.rule === "first-person"
        ? !/\b(I|my|My)\b/.test(f.revised)
        : !f.revised.startsWith(quick.find)),
  );
}

// A contact detail the software couldn't find has an empty "+ phone" slot
// in the document; its problem sits on that slot and its fix opens it.
const ADD_SLOT_FOR: Record<string, string> = {
  "missing-name": "__add-name__",
  "missing-email": "__add-email__",
  "missing-phone": "__add-phone__",
  "missing-location": "__add-location__",
};

// Gone once the user has filled the slot in.
function addedResolved(finding: Finding, fixes: ApprovedFix[]): boolean {
  const slot = ADD_SLOT_FOR[finding.rule];
  return !!slot && fixes.some((f) => f.original === slot && f.revised);
}

function quickFixLabel(fix: LineQuickFix): string {
  return fix.rule === "typo"
    ? `fix: ${fix.find} \u2192 ${fix.replace}`
    : 'fix: drop "I"';
}

// A typo is gone once every line the user changed that had the word no
// longer has it, whether they corrected the word or deleted the line. Any
// line type counts: a typo can sit in a title or an education line, which
// the inline recheck doesn't cover.
function typoResolved(word: string, fixes: ApprovedFix[]): boolean {
  const touched = fixes.filter((f) => hasWord(f.original, word));
  return touched.length > 0 && touched.every((f) => !hasWord(f.revised, word));
}

function transformToProblems(
  doc: Document,
  findings: Finding[],
  advisories: string[],
  feedback: Map<string, string>,
  ignored: Set<string>,
): string[] {
  const lines = [...doc.querySelectorAll<HTMLElement>("[data-source]")];

  const lineFor = (finding: Finding): HTMLElement | null => {
    const slot = ADD_SLOT_FOR[finding.rule];
    if (slot) {
      const empty = lines.find((el) => el.dataset.source === slot);
      if (empty) return empty;
    }
    if (finding.detected_value) {
      const bySlice = lines.find(
        (el) =>
          (el.dataset.source ?? "").slice(0, 60) === finding.detected_value,
      );
      if (bySlice) return bySlice;
    }
    if (finding.rule === "typo") {
      return (
        lines.find((el) =>
          hasWord(el.dataset.source ?? "", finding.detected_value),
        ) ?? null
      );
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
      // a real skills line, never the "+ add a line" placeholder
      const skillLines = doc.querySelectorAll<HTMLElement>(
        ".skills [data-source]:not(.add-slot)",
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
    const rules = target.dataset.probRule;
    target.dataset.probRule = rules ? `${rules},${finding.rule}` : finding.rule;
    if (ADD_SLOT_FOR[finding.rule] && target.classList.contains("add-slot")) {
      target.dataset.probAdd = finding.rule.replace("missing-", "");
    }
    if (finding.fix_hint && !target.dataset.probFix) {
      target.dataset.probFix = finding.fix_hint;
    }
    if (
      finding.quick_fix &&
      applyQuickFix(markerText(target), finding.rule, finding.quick_fix)
    ) {
      const quick: LineQuickFix[] = JSON.parse(
        target.dataset.probQuick ?? "[]",
      );
      quick.push({ ...finding.quick_fix, rule: finding.rule });
      target.dataset.probQuick = JSON.stringify(quick);
    }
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
  return endNotes;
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
  bulletOrder,
  focusLine,
  ignored,
  exporting,
  onDownload,
  onRevert,
  onEdit,
  onReorder,
  onToggleIgnore,
  matchOpen,
  onToggleMatch,
}: {
  result: ParseResponse;
  fixes: ApprovedFix[];
  sectionOrder: string[];
  bulletOrder: BulletOrder;
  // a line to open for editing, from step 4's "ask" steps. A new object
  // each time, so asking about the same line twice still opens it.
  focusLine: LineRef | null;
  ignored: Set<string>;
  exporting: boolean;
  onDownload: () => void;
  onRevert: (fix: ApprovedFix) => void;
  onEdit: (fix: ApprovedFix) => void;
  onReorder: (order: string[]) => void;
  onToggleIgnore: (key: string) => void;
  // the job match panel beside the CV
  matchOpen: boolean;
  onToggleMatch: () => void;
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
  // problems with no line to sit under, shown under the pane instead of
  // inside the document. Dismissal remembers the text it dismissed, so a
  // different set of notes comes back rather than staying hidden.
  const [offPageNotes, setOffPageNotes] = useState<string[]>([]);
  const [dismissedNotes, setDismissedNotes] = useState("");
  // no changes left = nothing to diff
  const mode = viewMode === "diff" && fixes.length === 0 ? "preview" : viewMode;
  // a fix with nothing on the other side is a deletion. Complaints about a
  // line that no longer exists are moot, so they leave the report with it.
  const deletions = fixes.filter((f) => !f.revised);
  const deletedText = new Set(deletions.map((f) => f.original.slice(0, 60)));
  const liveFindings = result.findings.filter(
    (f) =>
      !deletedText.has(f.detected_value) &&
      !(f.rule === "typo" && typoResolved(f.detected_value, fixes)) &&
      !leadingFixResolved(f, fixes) &&
      !addedResolved(f, fixes),
  );
  const visibleProblems = liveFindings.filter(
    (f) => !ignored.has(findingKey(f)),
  ).length;
  const hostRef = useRef<HTMLDivElement>(null);
  // "open this line": waits for the next projection if the pane isn't
  // showing an editable document yet
  const pendingFocusRef = useRef<LineRef | null>(null);
  const focusPendingRef = useRef<(() => void) | null>(null);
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
  // A verdict answers an edit. Once that edit is reverted, the line is the
  // original again and gets its original problems back, not the verdict.
  useEffect(() => {
    const live = new Set(fixes.map((f) => f.original));
    for (const original of [...feedbackRef.current.keys()]) {
      if (!live.has(original)) feedbackRef.current.delete(original);
    }
  }, [fixes]);
  const onToggleIgnoreRef = useRef(onToggleIgnore);
  onToggleIgnoreRef.current = onToggleIgnore;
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
        // problems view: one-click fix for a problem with one right answer
        const quickBtn = target?.closest?.(
          "[data-quick]",
        ) as HTMLElement | null;
        if (quickBtn) {
          event.preventDefault();
          const line = tipLineRef.current;
          const quick: LineQuickFix[] = JSON.parse(
            line?.dataset.probQuick ?? "[]",
          );
          const fix = quick[Number(quickBtn.getAttribute("data-quick"))];
          if (line && fix) applyQuickFixToLine(line, fix);
          if (tipRef.current) tipRef.current.style.display = "none";
          return;
        }
        // problems view: "add phone" opens the empty slot for typing
        if (target?.closest?.("[data-add]")) {
          event.preventDefault();
          if (tipRef.current) tipRef.current.style.display = "none";
          const slot = tipLineRef.current;
          if (slot) beginEdit(slot);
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
        const fixPattern = line.dataset.probFix;
        if (fixPattern) {
          const better = document.createElement("p");
          better.className = "tip-good";
          better.textContent = `Better: ${fixPattern}`;
          tip.appendChild(better);
        }
        const rules = document.createElement("p");
        rules.className = "tip-rule";
        rules.style.margin = "3px 0 0";
        rules.textContent = `cvlinter(${line.dataset.probRule ?? "parse"})`;
        tip.appendChild(rules);

        const actions = document.createElement("div");
        actions.className = "tip-actions";
        const quick: LineQuickFix[] = JSON.parse(
          line.dataset.probQuick ?? "[]",
        );
        quick.forEach((fix, i) => {
          const button = document.createElement("button");
          button.type = "button";
          button.className = "tip-quick";
          button.setAttribute("data-quick", String(i));
          button.textContent = quickFixLabel(fix);
          actions.appendChild(button);
        });
        if (line.dataset.probAdd) {
          const add = document.createElement("button");
          add.type = "button";
          add.className = "tip-quick";
          add.setAttribute("data-add", "");
          add.textContent = `add ${line.dataset.probAdd}`;
          actions.appendChild(add);
        }
        tipLineRef.current = line;
        const ignore = document.createElement("button");
        ignore.type = "button";
        ignore.setAttribute("data-ignore", line.dataset.probKey ?? "");
        ignore.textContent = "ignore";
        actions.appendChild(ignore);
        const hint = document.createElement("span");
        hint.className = "tip-rule";
        hint.textContent = "click to edit";
        actions.appendChild(hint);
        tip.appendChild(actions);

        tip.style.display = "block";
        tip.style.top = `${(lineBox.bottom - sheetBox.top) / zoom + 3}px`;
        tip.style.left = `${Math.max(0, (lineBox.left - sheetBox.left) / zoom)}px`;
      });
    }

    function hidePopup() {
      if (barRef.current) barRef.current.style.display = "none";
    }

    /* The bold popup, positioned over the selection like a word processor's.
       It lives inside the sheet so it travels with the document as the pane
       scrolls, and carries the inverse of the sheet's zoom so it stays the
       same readable size however the sheet is scaled. That inverse also
       scales its own offsets, hence multiplying them back. */
    function showPopupOverSelection(line: HTMLElement) {
      const bar = barRef.current;
      const sheet = bar?.parentElement as HTMLElement | null;
      if (!bar || !sheet) return;
      const selection = selectionIn(root);
      const range =
        selection && selection.rangeCount > 0 ? selection.getRangeAt(0) : null;
      if (
        !range ||
        range.collapsed ||
        !line.contains(range.startContainer) ||
        !line.contains(range.endContainer)
      ) {
        hidePopup();
        return;
      }
      const zoom = parseFloat(sheet.style.zoom) || 1;
      bar.style.display = "flex";
      bar.style.zoom = String(1 / zoom);
      const box = range.getBoundingClientRect();
      const sheetBox = sheet.getBoundingClientRect();
      const barBox = bar.getBoundingClientRect();
      const top = (box.top - sheetBox.top - barBox.height - 6) / zoom;
      const left =
        (box.left + box.width / 2 - sheetBox.left - barBox.width / 2) / zoom;
      bar.style.top = `${Math.max(0, top) * zoom}px`;
      bar.style.left = `${Math.max(0, left) * zoom}px`;
    }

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
            (original.slice(0, 60) === f.detected_value ||
              // no-metric is role-level: it belongs to every bullet
              // in that role
              (f.rule === "no-metric" && f.detected_value === where) ||
              (f.rule === "typo" && hasWord(original, f.detected_value))),
        )
        .map((f) => f.rule);
      lintLine(revised)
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
      onEditRef.current({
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
        hidePopup();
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
          const added = fixesRef.current.find((f) => f.original === original);
          if (added) onRevertRef.current(added);
          return;
        }
        onEditRef.current({
          where: line.dataset.where || "document",
          rule: isAdd ? "added" : revised ? "edited" : "deleted",
          original,
          revised,
        });
        if (!isAdd) recheckAfterEdit(line, original, revised);
      };
      const onBlur = () => finish(true);
      const onSelectionChange = () => showPopupOverSelection(line);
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
          showPopupOverSelection(line);
        }
      };
      activeEditRef.current = { el: line, finish };
      line.addEventListener("blur", onBlur);
      line.addEventListener("keydown", onKey);
      line.focus();

      // the bold popup follows the selection, so it appears the moment
      // there is something to bold and goes away when there isn't
      document.addEventListener("selectionchange", onSelectionChange);
    }

    focusPendingRef.current = () => {
      const want = pendingFocusRef.current;
      if (!want || mode === "diff") return;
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
        liveFindings,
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

    // The editing toolbar, one per rendered document. It floats over the
    // line being edited rather than living inside it, so its markup can
    // never land in the fix text.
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
        showPopupOverSelection(editing);
      });
      sheet.appendChild(bar);
      barRef.current = bar;
    } else {
      barRef.current = null;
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

  useEffect(() => {
    if (!focusLine) return;
    pendingFocusRef.current = focusLine;
    // the changes view can't be edited; the preview can
    setViewMode((v) => (v === "diff" ? "preview" : v));
    focusPendingRef.current?.();
  }, [focusLine]);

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
            <StatusChip preview={preview} updating={updating} />
          </div>
          {/* wraps rather than shrinking: on a phone the download button
              used to sit off the right edge of the screen */}
          <div className="flex flex-wrap items-center justify-end gap-3">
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
              type="button"
              onClick={onToggleMatch}
              aria-expanded={matchOpen}
              className={`shrink-0 rounded-md px-4 py-2 font-mono text-sm font-medium transition-colors duration-120 ease-out focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base ${matchOpen ? "border border-accent bg-accent/10 text-accent" : "bg-accent text-white hover:bg-accent-hover"}`}
            >
              {matchOpen ? "close match" : "match a role"}
            </button>
            <button
              onClick={onDownload}
              disabled={exporting}
              className="shrink-0 rounded-md border border-accent px-4 py-2 font-mono text-sm font-medium text-accent transition-colors duration-120 ease-out hover:bg-accent/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base disabled:pointer-events-none disabled:opacity-50"
            >
              {exporting ? "making PDF…" : "download"}
            </button>
          </div>
        </div>
        {/* the editing affordances, until the first change proves they landed */}
        {fixes.length === 0 && mode !== "diff" && (
          <p className="mt-2 font-mono text-xs text-ink-faint">
            click any line to edit it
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
          // Height is set from the scaled document (see applyZoom); this is
          // the pre-paint placeholder. The stable scrollbar gutter keeps the
          // width fixed, so a scrollbar appearing can't re-trigger the fit.
          className="h-[60vh] w-full overflow-y-auto overflow-x-hidden rounded-md border border-line bg-elevated [scrollbar-gutter:stable] lg:h-[1125px]"
        />
      )}

      {mode === "problems" &&
        offPageNotes.length > 0 &&
        dismissedNotes !== offPageNotes.join("\n") && (
          <div className="mt-3 flex items-start gap-3 rounded-md border border-warn/40 bg-warn/10 px-4 py-3">
            <ul className="min-w-0 flex-1 space-y-1">
              {offPageNotes.map((note) => (
                <li
                  key={note}
                  className="text-sm leading-relaxed text-ink-soft"
                >
                  {note}
                </li>
              ))}
            </ul>
            <button
              onClick={() => setDismissedNotes(offPageNotes.join("\n"))}
              aria-label="Dismiss these notes"
              className={quietAction}
            >
              close
            </button>
          </div>
        )}
    </aside>
  );
}

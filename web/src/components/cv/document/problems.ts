import {
  findingKey,
  type ApprovedFix,
  type Finding,
  type LineLintResponse,
  type QuickFix,
} from "@/lib/api";
import rules from "@/data/rules.json";
import { markerText } from "./bold";

// findingKey() is pipe-delimited, so a line carrying several findings needs
// a separator that can't appear inside a key.
export const KEY_SEPARATOR = "\u001f";

/* Problems mode, editor-style: the offending text gets a wavy underline in
   its severity colour, hovering it opens a diagnostic tooltip with the
   message and the rule id, and clicking it opens the line for editing.
   The tooltip is a single floating element positioned by script, never a
   child of an editable line — nesting it would put tooltip text inside the
   fix. */
export const PROBLEMS_CSS = `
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
  .prob-tip .tip-kind {
    margin-right: 6px;
    font-family: "Liberation Mono", Menlo, monospace;
    font-size: 7.5pt;
    color: var(--prob-color);
  }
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

// The CV line a job-match row points at, lit up while the pointer is on it.
export const HIGHLIGHT_CSS = `
  .line-highlight {
    background: rgba(201, 130, 30, 0.16);
    box-shadow: 0 0 0 2px rgba(201, 130, 30, 0.16);
    border-radius: 2px;
  }
`;

const squash = (text: string) => text.replace(/\s+/g, " ").trim();

/* The rendered line a job-match row means. Tailoring steps name a line by
   its original text (data-source); ask rows quote it as the user edited it
   and cut to 300 characters, so those match on the shown text's start. A
   skill is quoted alone ("Go"), so it lights the skills line holding it. */
export function lineForText(
  root: ParentNode,
  text: string,
): HTMLElement | null {
  const lines = [...root.querySelectorAll<HTMLElement>("[data-source]")];
  const want = squash(text);
  const start = want.slice(0, 120);
  const skill = new RegExp(
    `(^|[^\\w])${want.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}([^\\w]|$)`,
  );
  return (
    lines.find((el) => el.dataset.source === text) ??
    lines.find((el) => squash(el.textContent ?? "").startsWith(start)) ??
    [...root.querySelectorAll<HTMLElement>(".skills [data-source]")].find(
      (el) => skill.test(el.textContent ?? ""),
    ) ??
    null
  );
}

/* Verdicts answer an action the user just took, so unlike findings they are
   visible without hovering. Inside a list they must be list items. */
function attachVerdict(doc: Document, target: HTMLElement, text: string) {
  const tag = target.parentElement?.tagName === "UL" ? "li" : "div";
  const note = doc.createElement(tag);
  note.className = "verdict";
  note.textContent = text;
  target.after(note);
}

// A typo finding names the word, not the line (the word can sit in any
// section). Matched against a line's original text, so a line the user has
// since corrected still carries its finding and its verdict.
export function hasWord(text: string, word: string): boolean {
  return new RegExp(`(^|[^A-Za-z])${word}([^A-Za-z]|$)`).test(text);
}

/* A quick fix applied to a line's text, or null if it doesn't apply there
   (the word isn't on this line, or the line no longer starts with "I").
   A typo swaps the whole word everywhere on the line; anything else
   replaces the line's start. */
export function applyQuickFix(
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

export type LineQuickFix = QuickFix & { rule: string };

// A line-start quick fix (a leading "I") is done once the user's version of
// that line no longer starts that way, by the button or by hand.
function leadingFixResolved(finding: Finding, fixes: ApprovedFix[]): boolean {
  const quick = finding.quick_fix;
  if (!quick || finding.rule === "typo") return false;
  return fixes.some(
    (f) =>
      f.revised &&
      f.original === finding.detected_value &&
      (finding.rule === "first-person"
        ? !/\b(I|my|My)\b/.test(f.revised)
        : !f.revised.startsWith(quick.find)),
  );
}

// Rules whose detected text is a piece of a rendered line, not all of it.
const PART_OF_A_LINE = new Set(["employer-title-swap", "education-fragment"]);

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

/* Annotates the document in place and returns the notes that had no line to
   sit under (a missing phone number, an advisory about the whole CV). Those
   are the tool talking, not the CV, so they never get drawn into the page. */
export function transformToProblems(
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
      const exact = lines.find(
        (el) => el.dataset.source === finding.detected_value,
      );
      if (exact) return exact;
    }
    // both name a word, not a line: the word can sit in any section
    if (finding.rule === "typo" || finding.rule === "misread-letters") {
      return (
        lines.find((el) =>
          hasWord(el.dataset.source ?? "", finding.detected_value),
        ) ?? null
      );
    }
    if (finding.field_path === "summary") {
      return doc.querySelector<HTMLElement>('[data-where="summary"]');
    }
    // a company read as a job title, an education fragment: the detected
    // text is part of a rendered line
    if (PART_OF_A_LINE.has(finding.rule)) {
      const holder = lines.find((el) =>
        el.textContent?.includes(finding.detected_value),
      );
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

const METRIC_RULES = ["no-metric", "vague-claim", "responsibility-phrasing"];

/* "Is it better now?" — composed from what the line's parse-time rules
   said versus what the re-run says about the rewrite. */
export function verdictFor(
  priorRules: string[],
  lint: LineLintResponse,
): string {
  // only a rule the one-line check ran can count as fixed; the number
  // rules are judged by whether the line now has a number in it
  const resolved = priorRules.filter(
    (rule) =>
      lint.checked.includes(rule) &&
      !lint.hits.some((hit) => hit.rule === rule),
  );
  const wantsMetric = priorRules.some((rule) => METRIC_RULES.includes(rule));
  const unchecked = priorRules.filter(
    (rule) => !lint.checked.includes(rule) && !METRIC_RULES.includes(rule),
  );
  if (lint.hits.length === 0) {
    if (wantsMetric && !lint.has_metric) {
      return "Better. Still no number in it.";
    }
    if (unchecked.length > 0) return "Saved. We can't re-check this one here.";
    return "Looks good now.";
  }
  const still = lint.hits.map((hit) => hit.message).join(" ");
  return resolved.length > 0 ? `Better. Still: ${still}` : still;
}

/* The findings still worth showing after the user's edits: complaints about
   a deleted line leave with it, and a typo, a leading "I" or a missing
   contact detail the user has since fixed is gone. */
export function liveFindings(
  findings: Finding[],
  fixes: ApprovedFix[],
): Finding[] {
  const deletedText = new Set(
    fixes.filter((f) => !f.revised).map((f) => f.original),
  );
  return findings.filter(
    (f) =>
      !deletedText.has(f.detected_value) &&
      !(f.rule === "typo" && typoResolved(f.detected_value, fixes)) &&
      !leadingFixResolved(f, fixes) &&
      !addedResolved(f, fixes),
  );
}

function tipButton(
  label: string,
  attribute: string,
  value: string,
  quick: boolean,
) {
  const button = document.createElement("button");
  button.type = "button";
  if (quick) button.className = "tip-quick";
  button.setAttribute(attribute, value);
  button.textContent = label;
  return button;
}

// low = fix first, from the rule catalog (api/app/rules.py)
const PRIORITY = new Map(rules.map((rule) => [rule.id, rule.priority]));

function linePriority(line: HTMLElement): number {
  const ids = (line.dataset.probRule ?? "").split(",");
  return Math.min(...ids.map((id) => PRIORITY.get(id) ?? Infinity));
}

/* The flagged lines in the order to fix them: most urgent rule first, then
   top to bottom. */
export function byPriority(lines: HTMLElement[]): HTMLElement[] {
  return lines
    .map((line, i) => ({ line, i, p: linePriority(line) }))
    .sort((a, b) => a.p - b.p || a.i - b.i)
    .map(({ line }) => line);
}

export function firstMessage(line: HTMLElement): string {
  return (line.dataset.probMsg ?? "").split("\n")[0];
}

/* Fills the diagnostic tooltip for a flagged line: its messages, the better
   pattern, the rule ids, then the actions (quick fixes, "add phone",
   ignore, and "wrong?" to tell us the check misfired). The buttons carry data attributes the editor's one click handler
   reads. */
export function fillTooltip(tip: HTMLElement, line: HTMLElement) {
  tip.replaceChildren();
  // the squiggle colour in a word: errors and warnings are worth fixing,
  // notes are worth a thought
  const severity = line.dataset.probSeverity ?? "warning";
  tip.className = `prob-tip prob-${severity}`;
  const kind = document.createElement("span");
  kind.className = "tip-kind";
  kind.textContent = severity === "info" ? "consider" : "fix";
  (line.dataset.probMsg ?? "").split("\n").forEach((message, i) => {
    const row = document.createElement("p");
    row.style.margin = "0";
    if (i === 0) row.appendChild(kind);
    row.append(message);
    tip.appendChild(row);
  });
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
  const quick: LineQuickFix[] = JSON.parse(line.dataset.probQuick ?? "[]");
  quick.forEach((fix, i) =>
    actions.appendChild(
      tipButton(quickFixLabel(fix), "data-quick", String(i), true),
    ),
  );
  if (line.dataset.probAdd) {
    actions.appendChild(
      tipButton(`add ${line.dataset.probAdd}`, "data-add", "", true),
    );
  }
  actions.appendChild(
    tipButton("ignore", "data-ignore", line.dataset.probKey ?? "", false),
  );
  actions.appendChild(
    tipButton("wrong?", "data-flag", line.dataset.probRule ?? "", false),
  );
  const hint = document.createElement("span");
  hint.className = "tip-rule";
  hint.textContent = "click to edit";
  actions.appendChild(hint);
  tip.appendChild(actions);
}

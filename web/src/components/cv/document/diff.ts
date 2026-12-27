import type { ApprovedFix } from "@/lib/api";

/* GitHub-PR-style diff, in the CV's own layout: changed lines show the
   original struck through in red above the replacement in green, with the
   bullet marker swapped for a -/+ gutter. Built by transforming the same
   preview document, so it can never disagree with what downloads. */
export const DIFF_CSS = `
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

export function transformToDiff(doc: Document, deletions: ApprovedFix[]) {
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

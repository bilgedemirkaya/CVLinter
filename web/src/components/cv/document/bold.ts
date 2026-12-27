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
export function markerText(line: HTMLElement): string {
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

/* Chromium exposes ShadowRoot.getSelection; Firefox reports shadow nodes on
   the document selection instead. */
function selectionIn(root: ShadowRoot): Selection | null {
  const scoped = (
    root as ShadowRoot & { getSelection?: () => Selection | null }
  ).getSelection;
  return scoped ? scoped.call(root) : getSelection();
}

/* Wraps the selection in markers, or takes them off when they're already
   there, whether the selection includes them ("**Senior**") or sits inside
   them (just the word selected). With nothing selected it toggles the whole
   line, which is what a bare Cmd+B on a skills label or a role title should
   do. */
export function toggleBold(root: ShadowRoot, line: HTMLElement) {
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

/* The bold popup, positioned over the selection like a word processor's.
   It lives inside the sheet so it travels with the document as the pane
   scrolls, and carries the inverse of the sheet's zoom so it stays the
   same readable size however the sheet is scaled. That inverse also
   scales its own offsets, hence multiplying them back. Hidden when nothing
   on the line is selected. */
export function placeBoldBar(
  bar: HTMLElement | null,
  root: ShadowRoot,
  line: HTMLElement,
) {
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
    bar.style.display = "none";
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

"use client";

import { createContext, useContext, useState } from "react";
import type { ApprovedFix, BulletOrder, Level } from "@/lib/api";

/* Everything the user changes about a report: fixes to lines, the order of
   sections and bullets, problems they dismissed, the line a job-match
   step asked to open, and the line a job-match row points at. The CV editor and the job match both read and change
   it, so it lives in one place and reaches them through context. Nothing
   here is saved: a reset or a new upload throws it away. */

// A line of the document, as fixes key it: the entry it sits under and its
// original text.
export interface LineRef {
  where: string;
  source: string;
}

// Early in a career, education is the strongest credential, so it moves up.
// Only a default: the user's own reorder always wins.
const JUNIOR_ORDER = ["summary", "education"];
// One shared empty order: a fresh [] each render would look like a new
// order to the preview and re-fetch it on every page update.
const CLASSIC_ORDER: string[] = [];

export function useReportEditsState(level: Level | null) {
  const [fixes, setFixes] = useState<ApprovedFix[]>([]);
  // Section order from the preview's move controls; empty = the template's
  // classic order.
  const [sectionOrder, setSectionOrder] = useState<string[]>([]);
  // Bullet order per entry, from the job match's "move" steps.
  const [bulletOrder, setBulletOrder] = useState<BulletOrder>({});
  // Findings the user dismissed. Hides them; the score is untouched.
  const [ignored, setIgnored] = useState<Set<string>>(new Set());
  // A new object each time, so asking about the same line twice reopens it.
  const [focusLine, setFocusLine] = useState<LineRef | null>(null);
  // The text of the CV line the pointer is on in the job match, lit up in
  // the CV beside it. Wide screens only: on a phone the CV is out of view.
  const [highlight, setHighlight] = useState<string | null>(null);

  const shownSectionOrder =
    sectionOrder.length > 0
      ? sectionOrder
      : level === "junior"
        ? JUNIOR_ORDER
        : CLASSIC_ORDER;

  return {
    fixes,
    sectionOrder: shownSectionOrder,
    bulletOrder,
    ignored,
    focusLine,
    highlight,
    hasUnsavedWork:
      fixes.length > 0 ||
      sectionOrder.length > 0 ||
      Object.keys(bulletOrder).length > 0 ||
      ignored.size > 0,

    // One fix per original line: editing a line that already has a fix
    // replaces it instead of stacking a second one.
    addFix(fix: ApprovedFix) {
      setFixes((prev) => [
        ...prev.filter((f) => f.original !== fix.original),
        fix,
      ]);
    },
    revertFix(fix: ApprovedFix) {
      setFixes((prev) => prev.filter((f) => f !== fix));
    },
    reorderSections: setSectionOrder,
    // null puts the entry's bullets back in the CV's order
    reorderBullets(where: string, order: string[] | null) {
      setBulletOrder((prev) => {
        const next = { ...prev };
        if (order) next[where] = order;
        else delete next[where];
        return next;
      });
    },
    toggleIgnored(key: string) {
      setIgnored((prev) => {
        const next = new Set(prev);
        if (next.has(key)) next.delete(key);
        else next.add(key);
        return next;
      });
    },
    openLine(line: LineRef) {
      document.getElementById("fix")?.scrollIntoView({ block: "start" });
      setFocusLine({ ...line });
    },
    highlightLine(text: string | null) {
      if (text && !window.matchMedia("(min-width: 1024px)").matches) return;
      setHighlight(text);
    },
    reset() {
      setFixes([]);
      setSectionOrder([]);
      setBulletOrder({});
      setIgnored(new Set());
      setFocusLine(null);
    },
  };
}

export type ReportEdits = ReturnType<typeof useReportEditsState>;

const ReportEditsContext = createContext<ReportEdits | null>(null);

export const ReportEditsProvider = ReportEditsContext.Provider;

export function useReportEdits(): ReportEdits {
  const edits = useContext(ReportEditsContext);
  if (!edits) throw new Error("useReportEdits needs a ReportEditsProvider");
  return edits;
}

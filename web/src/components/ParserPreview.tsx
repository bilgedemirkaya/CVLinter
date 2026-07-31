"use client";

import type { ParseResponse } from "@/lib/api";
import { ChangesPanel } from "@/components/ChangesPanel";
import { ScoreCard } from "@/components/ScoreCard";
import type { ApprovedFix } from "@/components/FixFlow";
import { ExtractionView } from "@/components/results/ExtractionView";
import { Worklist } from "@/components/results/Worklist";

/* The report body, top to bottom: the score (how well, itemized), the
   worklist (what to do next, worst first), your approved changes, and the
   collapsed extraction view — the receipts. The verdict headline and the
   actions live in the report header in page.tsx. */

interface ParserPreviewProps {
  result: ParseResponse;
  fixes: ApprovedFix[];
  onApprove: (fix: ApprovedFix) => void;
}

export function ParserPreview({
  result,
  fixes,
  onApprove,
}: ParserPreviewProps) {
  return (
    <div>
      <div id="score" className="scroll-mt-6">
        {result.score && <ScoreCard score={result.score} />}
      </div>

      <div id="findings" className="scroll-mt-6">
        <Worklist result={result} onApprove={onApprove} />
      </div>

      {fixes.length > 0 && <ChangesPanel fixes={fixes} />}

      <div id="extraction" className="scroll-mt-6">
        <ExtractionView result={result} />
      </div>
    </div>
  );
}

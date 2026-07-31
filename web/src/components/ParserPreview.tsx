"use client";

import type { ParseResponse } from "@/lib/api";
import { ChangesPanel } from "@/components/ChangesPanel";
import { ScoreCard } from "@/components/ScoreCard";
import type { ApprovedFix } from "@/components/FixFlow";
import { ExtractionView } from "@/components/results/ExtractionView";
import { VerdictLine } from "@/components/results/VerdictLine";
import { Worklist } from "@/components/results/Worklist";

/* The results page, top to bottom: the verdict (did it survive?), the score
   (how well, itemized), the worklist (what to do next, worst first), your
   approved changes, and the collapsed extraction view — the receipts. The
   JD match panel follows in page.tsx. */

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
  const parseFindings = result.findings.filter((f) => f.lane === "parse");

  return (
    <div>
      <div className="mb-8">
        <VerdictLine signals={parseFindings} />
      </div>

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

"use client";

import type { ParseResponse } from "@/lib/api";
import { ScoreCard } from "@/components/ScoreCard";
import type { ApprovedFix } from "@/components/FixFlow";
import { ExtractionView } from "@/components/results/ExtractionView";
import { Worklist } from "@/components/results/Worklist";

/* The report body, top to bottom: the score (how well, itemized), the
   worklist (what to do next, worst first), and the collapsed extraction
   view — the receipts. The verdict headline and actions live in the report
   header in page.tsx; approved changes live in the preview pane's
   changelog. */

interface ParserPreviewProps {
  result: ParseResponse;
  fixes: ApprovedFix[];
  ignored: Set<string>;
  onApprove: (fix: ApprovedFix) => void;
  onToggleIgnore: (key: string) => void;
}

export function ParserPreview({
  result,
  fixes,
  ignored,
  onApprove,
  onToggleIgnore,
}: ParserPreviewProps) {
  return (
    <div>
      <div id="score" className="scroll-mt-6">
        {result.score && <ScoreCard score={result.score} />}
      </div>

      <div id="findings" className="scroll-mt-6">
        <Worklist
          result={result}
          fixes={fixes}
          ignored={ignored}
          onApprove={onApprove}
          onToggleIgnore={onToggleIgnore}
        />
      </div>

      <div id="extraction" className="scroll-mt-6">
        <ExtractionView result={result} />
      </div>
    </div>
  );
}

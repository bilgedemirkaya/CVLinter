"use client";

import { useEffect, useRef, useState } from "react";
import { Eyebrow } from "@/components/Eyebrow";

/* Two example CV bullets that lint themselves (roadmap 5a), demonstrating
   the real contract: the tool asks, the candidate answers, and the fix is
   composed only from their words. Deliberately NOT a "Quick Fix" — that
   label is reserved for mechanical corrections (the hero's typo). The rules
   shown are real; so is the ask-first flow.

   Sequenced after the hero. "Tighten my words" is clickable; a fixed line
   replays on click. Reduced motion renders the fixed lines statically. */

interface Example {
  bad: string;
  badFragment: string;
  rule: string;
  note: string;
  question: string;
  answer: string;
  fixed: string;
}

const EXAMPLES: Example[] = [
  {
    bad: "Improved performance by 300%.",
    badFragment: "Improved performance by 300%",
    rule: "vague-claim",
    note: "No baseline, no source. It reads as invented.",
    question: "What's the real number?",
    answer: "p95 went from 210ms to 130ms, it's in New Relic",
    fixed:
      "Cut p95 API latency 38%, from 210ms to 130ms, measured in New Relic.",
  },
  {
    bad: "Responsible for improving the checkout flow.",
    badFragment: "Responsible for",
    rule: "weak-opener",
    note: "Duty phrasing, not impact. Recruiters skim for outcomes.",
    question: "What changed because of this work?",
    answer: "conversion went up 12% after I rebuilt it",
    fixed: "Rebuilt the checkout flow, lifting conversion 12%.",
  },
];

// The hero runs ~4.6s; the first bullet lints just after it lands.
const START_DELAY_MS = 5200;
const BETWEEN_MS = 4200;
const ANSWER_MS = 30;
const PHASE = { question: 500, highlight: 600, fix: 450 };

type Stage = "waiting" | "popover" | "answering" | "highlight" | "fixed";

function LintLine({
  example,
  lineNo,
  startAt,
  reduced,
}: {
  example: Example;
  lineNo: number;
  startAt: number;
  reduced: boolean;
}) {
  const [stage, setStage] = useState<Stage>(reduced ? "fixed" : "waiting");
  const [answered, setAnswered] = useState(0);
  const timers = useRef<ReturnType<typeof setTimeout>[]>([]);

  function later(fn: () => void, ms: number) {
    timers.current.push(setTimeout(fn, ms));
  }

  function clearTimers() {
    timers.current.forEach(clearTimeout);
    timers.current = [];
  }

  useEffect(() => {
    setStage(reduced ? "fixed" : "waiting");
    if (!reduced) later(() => setStage("popover"), startAt);
    return clearTimers;
  }, [reduced, startAt]);

  useEffect(() => {
    if (stage === "popover") {
      setAnswered(0);
      later(() => setStage("answering"), PHASE.question);
    } else if (stage === "answering") {
      if (answered < example.answer.length) {
        later(() => setAnswered((n) => n + 1), ANSWER_MS);
      } else {
        later(() => setStage("highlight"), PHASE.highlight);
      }
    } else if (stage === "highlight") {
      later(() => setStage("fixed"), PHASE.fix);
    }
    return clearTimers;
  }, [stage, answered, example.answer.length]);

  function replay() {
    clearTimers();
    setStage("popover");
  }

  const fixed = stage === "fixed";
  const popoverOpen =
    stage === "popover" || stage === "answering" || stage === "highlight";
  const [before, after] = example.bad.split(example.badFragment);

  return (
    <div className="flex gap-3 py-1.5 font-mono text-sm leading-relaxed">
      <span className="w-4 shrink-0 select-none text-right text-ink-faint">
        {lineNo}
      </span>
      <div className="relative min-w-0">
        {fixed ? (
          <button
            onClick={replay}
            title="lint this line again"
            className="text-left text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {example.fixed}
          </button>
        ) : (
          <span className="text-ink-soft">
            {before}
            <span className="underline decoration-error decoration-wavy underline-offset-4">
              {example.badFragment}
            </span>
            {after}
          </span>
        )}

        {popoverOpen && (
          <span className="absolute left-4 top-full z-40 mt-2 block w-max max-w-[min(26rem,80vw)] rounded-md border border-line bg-elevated text-left shadow-sm">
            <span className="block px-4 py-3 font-mono text-xs leading-relaxed text-ink-soft">
              {example.note}{" "}
              <span className="text-ink-faint">cvlinter({example.rule})</span>
            </span>
            <span className="block border-t border-line px-4 py-2.5 font-mono text-xs leading-relaxed">
              <span className="text-ink-faint">{example.question}</span>
              <span className="mt-1 block text-ink">
                {example.answer.slice(0, answered)}
                {stage === "answering" && answered < example.answer.length && (
                  <span className="pulse-soft ml-0.5 inline-block h-[1em] w-[2px] translate-y-[0.15em] bg-accent" />
                )}
              </span>
            </span>
            <button
              onClick={() => {
                clearTimers();
                setStage("fixed");
              }}
              className={`block w-full border-t border-line px-4 py-2 text-left font-mono text-xs text-accent transition-colors duration-120 ease-out hover:bg-accent/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent ${
                stage === "highlight" ? "bg-accent/10" : ""
              }`}
            >
              Tighten my words →
            </button>
          </span>
        )}
      </div>
    </div>
  );
}

export function DemoLint() {
  const [reduced, setReduced] = useState(false);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setReduced(true);
    }
  }, []);

  return (
    <section className="rounded-lg border border-line bg-surface p-6">
      <Eyebrow>The same checks run on your CV</Eyebrow>
      {EXAMPLES.map((example, i) => (
        <LintLine
          key={example.rule}
          example={example}
          lineNo={i + 1}
          startAt={START_DELAY_MS + i * BETWEEN_MS}
          reduced={reduced}
        />
      ))}
      <p className="mt-4 text-xs leading-relaxed text-ink-faint">
        The substance comes from you. Suggestions use only your words, and a
        number you didn&apos;t state gets rejected.
      </p>
    </section>
  );
}

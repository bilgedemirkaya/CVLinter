"use client";

import { useEffect, useRef, useState } from "react";

/* The self-linting headline (roadmap 5a): the ESLint-homepage moment in our
   own design system. It types "Find and fix problms in your CV.", squiggles
   the misspelling, opens an editor-style diagnostic with a Quick Fix, and
   applies it. The whole product pitch, demonstrated instead of described.

   Honors prefers-reduced-motion: renders the corrected headline statically.
   Clicking the fixed word runs the lint again — the one quiet easter egg. */

const BEFORE = "Find and fix ";
const TYPO = "problms";
const FIXED = "problems";
const AFTER = " in your CV before an ATS does.";
const FULL = BEFORE + TYPO + AFTER;

const TYPE_MS = 45;
const PHASE = {
  squiggle: 500,
  tooltip: 600,
  highlight: 1600,
  fix: 500,
  close: 700,
};

type Stage = "typing" | "squiggle" | "tooltip" | "highlight" | "fixed" | "done";

export function HeroLint() {
  const [typed, setTyped] = useState(0);
  const [stage, setStage] = useState<Stage>("typing");
  const [reduced, setReduced] = useState(false);
  const timers = useRef<ReturnType<typeof setTimeout>[]>([]);

  function later(fn: () => void, ms: number) {
    timers.current.push(setTimeout(fn, ms));
  }

  function clearTimers() {
    timers.current.forEach(clearTimeout);
    timers.current = [];
  }

  function play() {
    clearTimers();
    // An explicit click is consent to motion — this also unblocks the stage
    // machine for reduced-motion users, who otherwise never see it run.
    setReduced(false);
    setTyped(0);
    setStage("typing");
  }

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      setReduced(true);
      setStage("done");
      return;
    }
    return clearTimers;
  }, []);

  useEffect(() => {
    if (reduced) return;
    if (stage === "typing") {
      if (typed < FULL.length) {
        later(() => setTyped((n) => n + 1), TYPE_MS);
      } else {
        later(() => setStage("squiggle"), PHASE.squiggle);
      }
    } else if (stage === "squiggle") {
      later(() => setStage("tooltip"), PHASE.tooltip);
    } else if (stage === "tooltip") {
      later(() => setStage("highlight"), PHASE.highlight);
    } else if (stage === "highlight") {
      later(() => setStage("fixed"), PHASE.fix);
    } else if (stage === "fixed") {
      later(() => setStage("done"), PHASE.close);
    }
    return clearTimers;
  }, [stage, typed, reduced]);

  const isFixed = stage === "fixed" || stage === "done";
  const word = isFixed ? FIXED : TYPO;
  const showSquiggle =
    stage === "squiggle" || stage === "tooltip" || stage === "highlight";
  const showTooltip = stage === "tooltip" || stage === "highlight";

  // While typing, render slices of the full (typo'd) string.
  const typedBefore = FULL.slice(0, Math.min(typed, BEFORE.length));
  const typedWord = FULL.slice(
    BEFORE.length,
    Math.max(BEFORE.length, Math.min(typed, BEFORE.length + TYPO.length)),
  );
  const typedAfter = FULL.slice(
    BEFORE.length + TYPO.length,
    Math.max(BEFORE.length + TYPO.length, typed),
  );
  const typing = stage === "typing";

  return (
    /* The final headline is rendered invisibly in the same grid cell as the
       animated one: the h1 is its finished height from the first keystroke,
       so typing never reflows the page. On a phone the tooltip hangs under
       the whole headline from its left edge: centred on the word, it ran
       off the screen. */
    <h1
      aria-label={`${BEFORE}${FIXED}${AFTER}`}
      className="relative grid text-4xl font-semibold leading-tight tracking-tight sm:text-5xl"
    >
      <span className="invisible col-start-1 row-start-1" aria-hidden>
        {BEFORE}
        {FIXED}
        {AFTER}
      </span>
      <span className="col-start-1 row-start-1" aria-hidden>
        {typing ? typedBefore : BEFORE}
        <span className="inline-block sm:relative">
          <span
            onClick={stage === "done" ? play : undefined}
            title={stage === "done" ? "run the check again" : undefined}
            className={`${stage === "done" ? "cursor-pointer" : ""} ${
              showSquiggle
                ? "underline decoration-error decoration-wavy decoration-2 underline-offset-8"
                : ""
            }`}
          >
            {typing ? typedWord : word}
          </span>

          {showTooltip && (
            <span className="absolute left-0 top-full z-40 mt-4 block w-max max-w-[min(26rem,85vw)] rounded-md sm:left-1/2 sm:-translate-x-1/2 border border-line bg-elevated text-left shadow-sm">
              <span className="block px-4 py-3 font-mono text-sm font-normal leading-relaxed tracking-normal text-ink-soft">
                &quot;problms&quot; looks misspelled. Did you mean
                &quot;problems&quot;?{" "}
                <span className="text-ink-faint">cvlinter(typo)</span>
              </span>
              <span
                className={`block border-t border-line px-4 py-2.5 font-mono text-sm font-normal tracking-normal text-accent transition-colors duration-120 ease-out ${
                  stage === "highlight" ? "bg-accent/10" : ""
                }`}
              >
                Quick Fix… <span className="text-ink-faint">(⌘.)</span>
              </span>
            </span>
          )}
        </span>
        {typing ? typedAfter : AFTER}
        {typing && (
          <span className="pulse-soft ml-0.5 inline-block h-[0.9em] w-[3px] translate-y-[0.1em] bg-accent" />
        )}
      </span>
    </h1>
  );
}

import { describe, expect, it } from "vitest";

import type { ApprovedFix, Finding } from "@/lib/api";

import { applyQuickFix, hasWord, liveFindings, verdictFor } from "./problems";

const OPENING = "Responsible for maintaining the payments dashboard and the ";
const FIRST = OPENING + "alerts";
const SECOND = OPENING + "on-call rota I ran";

function finding(
  rule: string,
  detected: string,
  extra: Partial<Finding> = {},
): Finding {
  return {
    lane: "content",
    rule,
    field_path: "work_experience[0].bullets[0]",
    severity: "warning",
    detected_value: detected,
    message: "m",
    affects_single_item: true,
    fix_hint: null,
    quick_fix: null,
    ...extra,
  };
}

function fix(original: string, revised: string): ApprovedFix {
  return { where: "Brightcart", rule: "edited", original, revised };
}

describe("liveFindings", () => {
  it("drops only the deleted line's problems, even when two lines open the same way", () => {
    const findings = [
      finding("weak-opener", FIRST),
      finding("weak-opener", SECOND),
    ];
    const live = liveFindings(findings, [fix(FIRST, "")]);
    expect(live.map((f) => f.detected_value)).toEqual([SECOND]);
  });

  it("clears a leading-I problem once that line no longer has it", () => {
    const quick = { find: "I designed", replace: "Designed" };
    const first = finding("first-person", "I designed the checkout tests", {
      quick_fix: quick,
    });
    const other = finding(
      "first-person",
      "I designed the checkout tests and more",
      {
        quick_fix: quick,
      },
    );
    const live = liveFindings(
      [first, other],
      [fix(first.detected_value, "Designed the checkout tests")],
    );
    expect(live).toEqual([other]);
  });

  it("clears a typo once every line that had the word no longer has it", () => {
    const typo = finding("typo", "Sofware");
    expect(
      liveFindings([typo], [fix("Sofware engineer", "Software engineer")]),
    ).toEqual([]);
    expect(
      liveFindings([typo], [fix("Built things", "Built more things")]),
    ).toEqual([typo]);
  });

  it("clears a missing phone once the slot is filled in", () => {
    const missing = finding("missing-phone", "(empty)", {
      field_path: "contact.phone",
    });
    expect(
      liveFindings([missing], [fix("__add-phone__", "+44 7700 900123")]),
    ).toEqual([]);
  });
});

describe("hasWord and applyQuickFix", () => {
  it("matches whole words only", () => {
    expect(hasWord("Built Sofware tools", "Sofware")).toBe(true);
    expect(hasWord("Built Sofwares", "Sofware")).toBe(false);
  });

  it("fixes every copy of a typo, and a leading I only at the start", () => {
    expect(
      applyQuickFix("Sofware and Sofware", "typo", {
        find: "Sofware",
        replace: "Software",
      }),
    ).toBe("Software and Software");
    expect(
      applyQuickFix("Shipped it", "typo", {
        find: "Sofware",
        replace: "Software",
      }),
    ).toBeNull();
    expect(
      applyQuickFix("I designed tests", "first-person", {
        find: "I designed",
        replace: "Designed",
      }),
    ).toBe("Designed tests");
  });
});

describe("verdictFor", () => {
  const BULLET = [
    "weak-opener",
    "long-bullet",
    "fragment-bullet",
    "first-person",
    "typo",
  ];
  const lint = (rules: string[], has_metric = false) => ({
    hits: rules.map((rule) => ({
      rule,
      severity: "warning" as const,
      message: `${rule}.`,
    })),
    checked: BULLET,
    has_metric,
  });

  it("says looks good only when every earlier rule was re-run and cleared", () => {
    expect(verdictFor(["weak-opener"], lint([]))).toBe("Looks good now.");
  });

  it("never claims a fix for a rule the line check can't run", () => {
    // tense is an AI check: nothing re-ran it
    expect(verdictFor(["tense-inconsistent"], lint([]))).toBe(
      "Saved. We can't re-check this one here.",
    );
  });

  it("asks for a number when the earlier problem was about one", () => {
    expect(verdictFor(["no-metric"], lint([]))).toBe(
      "Better. Still no number in it.",
    );
    expect(verdictFor(["no-metric"], lint([], true))).toBe("Looks good now.");
  });

  it("says better only when something it re-ran was fixed", () => {
    expect(verdictFor(["weak-opener"], lint(["long-bullet"]))).toBe(
      "Better. Still: long-bullet.",
    );
    expect(verdictFor(["tense-inconsistent"], lint(["long-bullet"]))).toBe(
      "long-bullet.",
    );
  });
});

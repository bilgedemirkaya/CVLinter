"use client";

import { useState } from "react";
import Link from "next/link";
import type { Level, PayInputs } from "@/lib/api";
import {
  PAY_COUNTRIES,
  countryInSentence,
  countryName,
  paySource,
  currencyOf,
  estimatePay,
  formatPay,
  isBigCity,
  parsePay,
  stateName,
  statesOf,
} from "@/lib/pay";
import { inlineAction } from "@/components/ui/styles";

/* The first thing on the report, and the biggest: people want to know
   what they could earn before they read anything about their CV.

   "Aim for": the upper bracket of what someone like you earns after a job
   switch, from the CV's years and location, or from the user's own pay if
   they type it. A goal to motivate, not a prediction, and the copy says
   so. Everything runs in the browser; the user can change every input. */

const FIELD =
  "rounded-md border border-line bg-base px-2 py-1 font-mono text-sm text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent";

const STEP =
  "h-7 w-7 rounded-md border border-line font-mono text-sm text-ink-soft transition-colors duration-120 ease-out hover:bg-elevated hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:pointer-events-none disabled:opacity-40";

const LEVEL_NAME: Record<Level, string> = {
  junior: "Junior",
  mid: "Mid-level",
  senior: "Senior",
  staff: "Staff",
};

// The level the user picked, or the one their years suggest.
function levelFor(level: Level | null, years: number): Level {
  if (level) return level;
  if (years >= 10) return "staff";
  if (years >= 6) return "senior";
  if (years >= 3) return "mid";
  return "junior";
}

// The hiring year a search starting now lands in: late in the year, that's
// next year.
function targetYear(): number {
  const now = new Date();
  return now.getFullYear() + (now.getMonth() >= 9 ? 1 : 0);
}

// The CV's city when it's in the chosen country and counts as big;
// otherwise the state (US) or the country.
function placeName(
  country: string,
  state: string,
  bigCity: boolean,
  inputs: PayInputs,
) {
  const area = state ? stateName(country, state) : countryInSentence(country);
  if (!bigCity) return area;
  if (inputs.city && inputs.country_code === country) {
    return inputs.city.split(",")[0].trim();
  }
  return `big cities in ${area}`;
}

const SORTED_COUNTRIES = [...PAY_COUNTRIES].sort((a, b) =>
  countryName(a).localeCompare(countryName(b)),
);

export function PayCheck({
  inputs,
  level,
}: {
  inputs: PayInputs;
  level: Level | null;
}) {
  const startCountry =
    inputs.country_code && PAY_COUNTRIES.includes(inputs.country_code)
      ? inputs.country_code
      : "";
  const [country, setCountry] = useState(startCountry);
  // "" is the whole country; the CV's state when it names one we have
  const cvState = (code: string) =>
    statesOf(code).some((s) => s.code === inputs.us_state)
      ? (inputs.us_state ?? "")
      : "";
  const [state, setState] = useState(cvState(startCountry));
  const states = country ? statesOf(country) : [];
  const [years, setYears] = useState(
    Math.max(0, Math.floor(inputs.years_experience ?? 0)),
  );
  const [bigCity, setBigCity] = useState(isBigCity(startCountry, inputs.city));
  const [payText, setPayText] = useState("");

  const currentPay = parsePay(payText);
  const currency = country ? currencyOf(country) : null;
  const estimate = country
    ? estimatePay({ country, state: state || null, years, bigCity, currentPay })
    : null;

  return (
    <section className="rounded-lg border border-line bg-surface p-6">
      <div className="min-h-[5.5rem]">
        {!country && (
          <p className="text-sm text-ink-soft">Pick your country.</p>
        )}
        {estimate?.kind === "no-data" && (
          <p className="text-sm text-ink-soft">
            Not enough data here. Add your current pay below.
          </p>
        )}
        {estimate?.kind === "estimate" && (
          <>
            <p className="text-sm text-ink-soft">Aim for</p>
            <p className="mt-1 font-mono text-4xl font-semibold tabular-nums text-accent sm:text-5xl">
              {formatPay(estimate.aim[0], estimate.currency)}
              <span className="mx-2 text-2xl font-normal text-ink-faint sm:text-3xl">
                to
              </span>
              {formatPay(estimate.aim[1], estimate.currency)}
              <span className="ml-3 text-lg font-normal text-ink-faint">
                a year
              </span>
            </p>
            <p className="mt-1 text-sm text-ink-soft">
              {LEVEL_NAME[levelFor(level, years)]} roles in{" "}
              {placeName(country, state, bigCity, inputs)}, {targetYear()}.
            </p>
          </>
        )}
      </div>

      <div className="mt-5 flex flex-wrap items-center gap-x-6 gap-y-3 text-sm text-ink-soft">
        <label className="flex items-center gap-2">
          Country
          <select
            value={country}
            onChange={(e) => {
              setCountry(e.target.value);
              setState(cvState(e.target.value));
              setBigCity(isBigCity(e.target.value, inputs.city));
            }}
            className={FIELD}
          >
            <option value="">choose</option>
            {SORTED_COUNTRIES.map((code) => (
              <option key={code} value={code}>
                {countryName(code)}
              </option>
            ))}
          </select>
        </label>

        {states.length > 0 && (
          <label className="flex items-center gap-2">
            State
            <select
              value={state}
              onChange={(e) => setState(e.target.value)}
              className={FIELD}
            >
              <option value="">whole country</option>
              {states.map((s) => (
                <option key={s.code} value={s.code}>
                  {s.name}
                </option>
              ))}
            </select>
          </label>
        )}

        <div className="flex items-center gap-2">
          <span id="pay-years">Years</span>
          <button
            onClick={() => setYears((y) => Math.max(0, y - 1))}
            disabled={years === 0}
            aria-label="One year less"
            className={STEP}
          >
            −
          </button>
          <span
            aria-labelledby="pay-years"
            className="w-6 text-center font-mono tabular-nums text-ink"
          >
            {years}
          </span>
          <button
            onClick={() => setYears((y) => Math.min(40, y + 1))}
            aria-label="One year more"
            className={STEP}
          >
            +
          </button>
        </div>

        <label className="flex items-center gap-2">
          <input
            type="checkbox"
            checked={bigCity}
            onChange={(e) => setBigCity(e.target.checked)}
            className="accent-accent"
          />
          Big city
        </label>

        <label className="flex items-center gap-2">
          Current pay{currency ? ` (${currency})` : ""}
          <input
            inputMode="numeric"
            value={payText}
            onChange={(e) => setPayText(e.target.value)}
            placeholder="optional"
            className={`${FIELD} w-28`}
          />
        </label>
      </div>

      <p className="mt-4 text-xs leading-relaxed text-ink-faint">
        {estimate?.kind === "estimate" && estimate.basis.from === "entry"
          ? "Base salary only: the better half of what developers earn in their first two years. A rough goal, not an offer."
          : "Base salary only: the top of the market plus a job-switch raise, which is a rule of thumb, not data. A rough goal, not an offer."}{" "}
        Your current pay stays in your browser. Data:{" "}
        {paySource(country, state || null)}
        {estimate?.kind === "estimate" &&
        estimate.basis.from !== "own" &&
        estimate.basis.answers > 0
          ? `, ${estimate.basis.estimated ? "estimated from " : ""}${estimate.basis.answers.toLocaleString("en")} answers`
          : ""}
        .{" "}
        <Link href="/guide#pay" className={inlineAction}>
          How
        </Link>
      </p>
    </section>
  );
}

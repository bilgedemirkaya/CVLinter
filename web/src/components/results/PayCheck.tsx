"use client";

import { useState } from "react";
import Link from "next/link";
import type { PayInputs } from "@/lib/api";
import {
  PAY_COUNTRIES,
  PAY_SOURCE,
  countryName,
  currencyOf,
  estimatePay,
  formatPay,
  isBigCity,
  parsePay,
} from "@/lib/pay";

/* "What you could ask for next": a rough pay range from the CV's years of
   experience and location, or from the user's own pay if they type it.
   Everything here runs in the browser; the inputs start from what the CV
   says and the user can change any of them. A rough guess for fun and
   motivation, and the copy says so. */

const FIELD =
  "rounded-md border border-line bg-base px-2 py-1 font-mono text-sm text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent";

const STEP =
  "h-7 w-7 rounded-md border border-line font-mono text-sm text-ink-soft transition-colors duration-120 ease-out hover:bg-elevated hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent disabled:pointer-events-none disabled:opacity-40";

const SORTED_COUNTRIES = [...PAY_COUNTRIES].sort((a, b) =>
  countryName(a).localeCompare(countryName(b)),
);

export function PayCheck({ inputs }: { inputs: PayInputs }) {
  const startCountry =
    inputs.country_code && PAY_COUNTRIES.includes(inputs.country_code)
      ? inputs.country_code
      : "";
  const [country, setCountry] = useState(startCountry);
  const [years, setYears] = useState(
    Math.max(0, Math.floor(inputs.years_experience ?? 0)),
  );
  const [bigCity, setBigCity] = useState(isBigCity(startCountry, inputs.city));
  const [payText, setPayText] = useState("");

  const currentPay = parsePay(payText);
  const currency = country ? currencyOf(country) : null;
  const estimate = country
    ? estimatePay({ country, years, bigCity, currentPay })
    : null;

  return (
    <section className="rounded-lg border border-line bg-surface p-6">
      <div className="min-h-[4rem]">
        {!country && (
          <p className="text-sm text-ink-soft">Pick your country.</p>
        )}
        {estimate?.kind === "too-early" && (
          <p className="text-sm text-ink-soft">
            Too early for a range. Add your pay below.
          </p>
        )}
        {estimate?.kind === "no-data" && (
          <p className="text-sm text-ink-soft">
            Not enough data here. Add your pay below.
          </p>
        )}
        {estimate?.kind === "estimate" && (
          <>
            <p className="font-mono text-3xl font-semibold tabular-nums text-ink">
              {formatPay(estimate.next[0], estimate.currency)} to{" "}
              {formatPay(estimate.next[1], estimate.currency)}
              <span className="ml-2 text-base font-normal text-ink-faint">
                a year
              </span>
            </p>
            <p className="mt-2 text-sm text-ink-soft">
              {estimate.basis.from === "own"
                ? `Your ${formatPay(estimate.basis.pay, estimate.currency)}`
                : `Typical now: ${formatPay(estimate.basis.range[0], estimate.currency)} to ${formatPay(estimate.basis.range[1], estimate.currency)}`}
              , plus the 10% to 40% people usually get for changing jobs.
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
          Your pay{currency ? ` (${currency})` : ""}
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
        A rough guess. Your pay stays in your browser. Data: {PAY_SOURCE}{" "}
        (ODbL).{" "}
        <Link href="/guide#pay" className="text-accent hover:text-accent-hover">
          How
        </Link>
      </p>
    </section>
  );
}

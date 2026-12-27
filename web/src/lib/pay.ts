import payTable from "@/data/pay-table.json";

/* The pay check's arithmetic, kept apart from the component so the method
   /guide#pay describes lives in one place. It runs in the browser only:
   pay the user types never leaves their device.

   The method, in order:
   1. A starting range: the user's own pay if they gave it, otherwise the
      middle half of what developers in their country with the same years
      of experience earn (Stack Overflow Developer Survey, built by
      api/scripts/build_pay_table.py).
   2. Big cities pay more: +10% on the low end, +15% on the high end.
   3. Changing jobs usually brings a raise: +10% on the low end, +40% on
      the high end. That's our assumption, not data, and /guide says so. */

export const CITY_BUMP = [0.1, 0.15] as const;
// A job switch usually brings 10% to 40%. The aim is the upper part of
// that: from 25% on your own pay, up to 40% on the market's top quarter.
export const SWITCH_RAISE = [0.1, 0.4] as const;
export const AIM_FROM_OWN_PAY = 0.25;

type Band = { range: number[]; answers: number };
// `source` is set for a country the survey can't cover (Turkey).
type Country = {
  currency: string;
  bands: Record<string, Band>;
  source?: string;
};

const COUNTRIES = payTable.countries as Record<string, Country>;

// Where a country's numbers come from, for the credit under the range.
export function paySource(code: string): string {
  return COUNTRIES[code]?.source ?? `${payTable.source} (ODbL)`;
}
export const PAY_COUNTRIES = Object.keys(COUNTRIES);

// Where developer pay runs clearly above the rest of the country. Matched
// against the city the CV gives; the user can always flip it.
const BIG_CITIES: Record<string, string[]> = {
  US: [
    "new york",
    "san francisco",
    "seattle",
    "boston",
    "los angeles",
    "san jose",
  ],
  GB: ["london"],
  DE: ["berlin", "munich", "münchen", "frankfurt", "hamburg"],
  FR: ["paris"],
  NL: ["amsterdam"],
  CA: ["toronto", "vancouver"],
  AU: ["sydney", "melbourne"],
  ES: ["madrid", "barcelona"],
  IT: ["milan", "milano"],
  PL: ["warsaw", "warszawa", "krakow", "kraków"],
  TR: ["istanbul", "İstanbul"],
  SE: ["stockholm"],
  CH: ["zurich", "zürich", "geneva"],
  IN: ["bangalore", "bengaluru", "mumbai", "hyderabad", "pune"],
  BR: ["são paulo", "sao paulo"],
  IE: ["dublin"],
  AT: ["vienna", "wien"],
  DK: ["copenhagen"],
  NO: ["oslo"],
  FI: ["helsinki"],
  BE: ["brussels"],
  PT: ["lisbon", "lisboa"],
  CZ: ["prague", "praha"],
  JP: ["tokyo"],
  MX: ["mexico city"],
  IL: ["tel aviv"],
  RO: ["bucharest"],
  HU: ["budapest"],
  GR: ["athens"],
  NZ: ["auckland"],
  ZA: ["johannesburg", "cape town"],
};

export function isBigCity(country: string, city: string | null): boolean {
  if (!city) return false;
  const name = city.trim().toLowerCase();
  return (BIG_CITIES[country] ?? []).some((big) => name.includes(big));
}

export function currencyOf(country: string): string | null {
  return COUNTRIES[country]?.currency ?? null;
}

function bandFor(country: Country, years: number) {
  const whole = Math.floor(years);
  const keys = Object.keys(country.bands);
  const key = keys.find((k) => {
    // "3-5" is inclusive; "15+" has no upper end
    const [lo, hi = Infinity] = k.replace("+", "").split("-").map(Number);
    return whole >= lo && whole <= hi;
  });
  return key ? { key, band: country.bands[key] } : null;
}

const round = (value: number) => Math.round(value / 1000) * 1000;

export type PayInput = {
  country: string;
  years: number;
  bigCity: boolean;
  currentPay: number | null;
};

export type PayEstimate =
  | { kind: "too-early" }
  | { kind: "no-data" }
  | {
      kind: "estimate";
      currency: string;
      // what to aim for in the next job: the upper bracket
      aim: [number, number];
      basis:
        | { from: "own"; pay: number }
        | { from: "survey"; answers: number; band: string };
    };

function cityAdjusted(range: number[], bigCity: boolean): [number, number] {
  const [low, high] = [range[0], range[2]];
  return bigCity
    ? [round(low * (1 + CITY_BUMP[0])), round(high * (1 + CITY_BUMP[1]))]
    : [low, high];
}

export function estimatePay(input: PayInput): PayEstimate {
  const country = COUNTRIES[input.country];
  if (!country) return { kind: "no-data" };
  const found = bandFor(country, input.years);

  if (input.currentPay && input.currentPay > 0) {
    return {
      kind: "estimate",
      currency: country.currency,
      aim: [
        round(input.currentPay * (1 + AIM_FROM_OWN_PAY)),
        round(input.currentPay * (1 + SWITCH_RAISE[1])),
      ],
      basis: { from: "own", pay: input.currentPay },
    };
  }
  if (input.years < 1) return { kind: "too-early" };
  if (!found) return { kind: "no-data" };
  // where the top quarter of developers like you starts, and that plus
  // the top job-switch raise
  const top = cityAdjusted(found.band.range, input.bigCity)[1];
  return {
    kind: "estimate",
    currency: country.currency,
    aim: [top, round(top * (1 + SWITCH_RAISE[1]))],
    basis: { from: "survey", answers: found.band.answers, band: found.key },
  };
}

export function formatPay(amount: number, currency: string): string {
  return new Intl.NumberFormat("en", {
    style: "currency",
    currency,
    notation: "compact",
    // "₺" rather than "TRY"; other currencies keep the symbol that tells
    // them apart ("CA$", not "$")
    currencyDisplay: currency === "TRY" ? "narrowSymbol" : "symbol",
    maximumFractionDigits: amount >= 1_000_000 ? 1 : 0,
  }).format(amount);
}

export function countryName(code: string): string {
  return new Intl.DisplayNames(["en"], { type: "region" }).of(code) ?? code;
}

// "developers in the United Kingdom", not "in United Kingdom"
const NEEDS_THE = new Set(["GB", "US", "NL", "CZ"]);

export function countryInSentence(code: string): string {
  return NEEDS_THE.has(code) ? `the ${countryName(code)}` : countryName(code);
}

// "60000", "60,000", "60k" and "£60k" all mean 60,000.
export function parsePay(text: string): number | null {
  const match = text.replace(/[\s,]/g, "").match(/(\d+(?:\.\d+)?)(k)?/i);
  if (!match) return null;
  const amount = Number(match[1]) * (match[2] ? 1000 : 1);
  return amount > 0 ? amount : null;
}

// Typical pay for a job, from the post's country, city and years: the
// survey's middle half for that band. No raise on top: this is what the
// role pays, not what to ask for. Null when the survey can't say.
export function rolePay(
  country: string,
  years: number,
  city: string | null,
): { currency: string; range: [number, number] } | null {
  const data = COUNTRIES[country];
  if (!data) return null;
  const found = bandFor(data, Math.max(1, years));
  if (!found) return null;
  return {
    currency: data.currency,
    range: cityAdjusted(found.band.range, isBigCity(country, city)),
  };
}

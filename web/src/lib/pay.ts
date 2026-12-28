import payTable from "@/data/pay-table.json";

/* The pay check's arithmetic, kept apart from the component so the method
   /guide#pay describes lives in one place. It runs in the browser only:
   pay the user types never leaves their device.

   The method, in order:
   1. With the user's own pay: aim for +25% to +40% on it.
   2. With no experience yet: the better half of what developers in their
      first two years earn there (median to where the top quarter starts),
      same place adjustments, no switch raise: there's no job to switch from.
   3. Otherwise: the middle half of what developers in their country with
      the same years of experience earn (Stack Overflow Developer Survey,
      built by api/scripts/build_pay_table.py), scaled by the state's pay
      in the US, +10% on the low end and +15% on the high end in a big
      city. The aim starts where the top quarter starts and goes 40% above
      it.
   The 40% is the top of the usual 10% to 40% raise for changing jobs:
   our assumption, not data, and /guide says so. */

export const CITY_BUMP = [0.1, 0.15] as const;
// A job switch usually brings 10% to 40%; the aim tops out at the 40%.
export const SWITCH_RAISE = 0.4;
export const AIM_FROM_OWN_PAY = 0.25;

// `estimated`: too few answers of its own, so scaled from the country's
// answers across all years
type Band = { range: number[]; answers: number; estimated?: boolean };
type State = { name: string; factor: number };
// `source` is set for a country the survey can't cover (Turkey); `states`
// only for the US.
type Country = {
  currency: string;
  bands: Record<string, Band>;
  source?: string;
  states?: Record<string, State>;
  state_source?: string;
};

const COUNTRIES = payTable.countries as Record<string, Country>;

// Where a country's numbers come from, for the credit under the range.
export function paySource(code: string, state: string | null = null): string {
  const country = COUNTRIES[code];
  const base = country?.source ?? `${payTable.source} (ODbL)`;
  return state && country?.state_source
    ? `${base} and ${country.state_source}`
    : base;
}

// The states a country's pay can be scaled by, by name: only the US.
export function statesOf(code: string): { code: string; name: string }[] {
  return Object.entries(COUNTRIES[code]?.states ?? {})
    .map(([state, { name }]) => ({ code: state, name }))
    .sort((a, b) => a.name.localeCompare(b.name));
}

export function stateName(country: string, state: string): string {
  return COUNTRIES[country]?.states?.[state]?.name ?? state;
}

// A state the table has no figure for counts as the whole country.
function stateFactor(country: Country, state: string | null): number {
  return (state && country.states?.[state]?.factor) || 1;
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
  state: string | null;
  years: number;
  bigCity: boolean;
  currentPay: number | null;
};

export type PayEstimate =
  | { kind: "no-data" }
  | {
      kind: "estimate";
      currency: string;
      // what to aim for in the next job: the upper bracket
      aim: [number, number];
      basis:
        | { from: "own"; pay: number }
        | {
            // "entry": no experience yet, so a first job's range
            from: "survey" | "entry";
            answers: number;
            band: string;
            estimated: boolean;
          };
    };

function placeAdjusted(
  range: number[],
  factor: number,
  bigCity: boolean,
): [number, number] {
  const [low, high] = [range[0] * factor, range[2] * factor];
  return bigCity
    ? [round(low * (1 + CITY_BUMP[0])), round(high * (1 + CITY_BUMP[1]))]
    : [round(low), round(high)];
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
        round(input.currentPay * (1 + SWITCH_RAISE)),
      ],
      basis: { from: "own", pay: input.currentPay },
    };
  }
  if (!found) return { kind: "no-data" };
  const factor = stateFactor(country, input.state);
  const basis = {
    answers: found.band.answers,
    band: found.key,
    estimated: found.band.estimated ?? false,
  };
  if (input.years < 1) {
    // a first job: from the median of the 0-2 band to where its top
    // quarter starts
    const [, median, topStart] = found.band.range;
    return {
      kind: "estimate",
      currency: country.currency,
      aim: placeAdjusted([median, median, topStart], factor, input.bigCity),
      basis: { from: "entry", ...basis },
    };
  }
  // where the top quarter of developers like you starts, and that plus
  // the top job-switch raise
  const top = placeAdjusted(found.band.range, factor, input.bigCity)[1];
  return {
    kind: "estimate",
    currency: country.currency,
    aim: [top, round(top * (1 + SWITCH_RAISE))],
    basis: { from: "survey", ...basis },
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

// Typical pay for a job, from the post's country, state, city and years:
// the survey's middle half for that band. No raise on top: this is what
// the role pays, not what to ask for. Null when the survey can't say.
export function rolePay(
  country: string,
  years: number,
  city: string | null,
  state: string | null,
): { currency: string; range: [number, number] } | null {
  const data = COUNTRIES[country];
  if (!data) return null;
  const found = bandFor(data, Math.max(1, years));
  if (!found) return null;
  return {
    currency: data.currency,
    range: placeAdjusted(
      found.band.range,
      stateFactor(data, state),
      isBigCity(country, city),
    ),
  };
}

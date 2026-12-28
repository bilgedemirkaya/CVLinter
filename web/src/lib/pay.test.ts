import { describe, expect, it } from "vitest";

import payTable from "@/data/pay-table.json";

import {
  AIM_FROM_OWN_PAY,
  CITY_BUMP,
  SWITCH_RAISE,
  estimatePay,
  isBigCity,
  parsePay,
  paySource,
  rolePay,
  statesOf,
} from "./pay";

// read from the table so a rebuilt survey doesn't break the tests
const gb = (
  payTable.countries as Record<
    string,
    { bands: Record<string, { range: number[] }> }
  >
).GB;
const top = gb.bands["3-5"].range[2];
const us = payTable.countries.US;
const round = (n: number) => Math.round(n / 1000) * 1000;

describe("estimatePay", () => {
  it("aims from where the top quarter starts, plus the top switch raise", () => {
    const result = estimatePay({
      country: "GB",
      state: null,
      years: 4,
      bigCity: false,
      currentPay: null,
    });
    expect(result).toMatchObject({
      kind: "estimate",
      currency: "GBP",
      aim: [top, round(top * (1 + SWITCH_RAISE))],
      basis: { from: "survey", band: "3-5" },
    });
  });

  it("adds the big city bump to the top of the band", () => {
    const result = estimatePay({
      country: "GB",
      state: null,
      years: 4,
      bigCity: true,
      currentPay: null,
    });
    const cityTop = round(top * (1 + CITY_BUMP[1]));
    expect(result).toMatchObject({
      aim: [cityTop, round(cityTop * (1 + SWITCH_RAISE))],
    });
  });

  it("uses the user's own pay when they give it", () => {
    const result = estimatePay({
      country: "GB",
      state: null,
      years: 4,
      bigCity: true,
      currentPay: 80000,
    });
    expect(result).toMatchObject({
      aim: [
        round(80000 * (1 + AIM_FROM_OWN_PAY)),
        round(80000 * (1 + SWITCH_RAISE)),
      ],
      basis: { from: "own", pay: 80000 },
    });
  });

  it("gives a first job's range with no experience: median to top quarter, no switch raise", () => {
    const band = payTable.countries.GB.bands["0-2"];
    expect(
      estimatePay({
        country: "GB",
        state: null,
        years: 0,
        bigCity: false,
        currentPay: null,
      }),
    ).toMatchObject({
      kind: "estimate",
      aim: [band.range[1], band.range[2]],
      basis: { from: "entry", band: "0-2" },
    });
  });

  it("says nothing for a country the survey lacks", () => {
    expect(
      estimatePay({
        country: "XX",
        state: null,
        years: 4,
        bigCity: false,
        currentPay: null,
      }),
    ).toEqual({
      kind: "no-data",
    });
  });
});

describe("US states", () => {
  it("scales the band by the state's pay", () => {
    const factor = us.states.TX.factor;
    const usTop = us.bands["6-9"].range[2];
    const result = estimatePay({
      country: "US",
      state: "TX",
      years: 7,
      bigCity: false,
      currentPay: null,
    });
    const stateTop = round(usTop * factor);
    expect(result).toMatchObject({
      aim: [stateTop, round(stateTop * (1 + SWITCH_RAISE))],
    });
  });

  it("puts states in different places, and none means the whole country", () => {
    const aimIn = (state: string | null) =>
      estimatePay({
        country: "US",
        state,
        years: 7,
        bigCity: false,
        currentPay: null,
      });
    const ca = aimIn("CA");
    const ms = aimIn("MS");
    if (ca.kind !== "estimate" || ms.kind !== "estimate") throw new Error();
    expect(ca.aim[0]).toBeGreaterThan(ms.aim[0]);
    expect(aimIn("ZZ")).toEqual(aimIn(null));
  });

  it("lists states by name, only for the US, and credits BLS when one is picked", () => {
    const names = statesOf("US").map((s) => s.name);
    expect(names).toContain("Texas");
    expect(names).toEqual([...names].sort((a, b) => a.localeCompare(b)));
    expect(statesOf("GB")).toEqual([]);
    expect(paySource("US", "TX")).toContain("BLS");
    expect(paySource("US", null)).not.toContain("BLS");
  });

  it("gives a US job's typical pay for its state", () => {
    const band = us.bands["3-5"].range;
    const factor = us.states.CA.factor;
    expect(rolePay("US", 4, null, "CA")).toEqual({
      currency: "USD",
      range: [round(band[0] * factor), round(band[2] * factor)],
    });
  });
});

describe("parsePay", () => {
  it.each([
    ["60000", 60000],
    ["60,000", 60000],
    ["60k", 60000],
    ["£60K", 60000],
    ["", null],
    ["0", null],
  ])("%s -> %s", (text, expected) => {
    expect(parsePay(text)).toBe(expected);
  });
});

describe("rolePay and isBigCity", () => {
  it("knows London is a big city and Leeds isn't", () => {
    expect(isBigCity("GB", "London, UK")).toBe(true);
    expect(isBigCity("GB", "Leeds")).toBe(false);
    expect(isBigCity("GB", null)).toBe(false);
  });

  it("gives a job's typical pay with no raise on top", () => {
    const band = gb.bands["3-5"].range;
    expect(rolePay("GB", 4, "Leeds", null)).toEqual({
      currency: "GBP",
      range: [band[0], band[2]],
    });
    expect(rolePay("XX", 4, null, null)).toBeNull();
  });
});

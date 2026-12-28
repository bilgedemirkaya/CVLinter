import { describe, expect, it } from "vitest";

import payTable from "@/data/pay-table.json";

import {
  AIM_FROM_OWN_PAY,
  CITY_BUMP,
  SWITCH_RAISE,
  estimatePay,
  isBigCity,
  parsePay,
  rolePay,
} from "./pay";

// read from the table so a rebuilt survey doesn't break the tests
const gb = (
  payTable.countries as Record<
    string,
    { bands: Record<string, { range: number[] }> }
  >
).GB;
const top = gb.bands["3-5"].range[2];
const round = (n: number) => Math.round(n / 1000) * 1000;

describe("estimatePay", () => {
  it("aims from where the top quarter starts, plus the top switch raise", () => {
    const result = estimatePay({
      country: "GB",
      years: 4,
      bigCity: false,
      currentPay: null,
    });
    expect(result).toMatchObject({
      kind: "estimate",
      currency: "GBP",
      aim: [top, round(top * (1 + SWITCH_RAISE[1]))],
      basis: { from: "survey", band: "3-5" },
    });
  });

  it("adds the big city bump to the top of the band", () => {
    const result = estimatePay({
      country: "GB",
      years: 4,
      bigCity: true,
      currentPay: null,
    });
    const cityTop = round(top * (1 + CITY_BUMP[1]));
    expect(result).toMatchObject({
      aim: [cityTop, round(cityTop * (1 + SWITCH_RAISE[1]))],
    });
  });

  it("uses the user's own pay when they give it", () => {
    const result = estimatePay({
      country: "GB",
      years: 4,
      bigCity: true,
      currentPay: 80000,
    });
    expect(result).toMatchObject({
      aim: [
        round(80000 * (1 + AIM_FROM_OWN_PAY)),
        round(80000 * (1 + SWITCH_RAISE[1])),
      ],
      basis: { from: "own", pay: 80000 },
    });
  });

  it("says nothing for less than a year, or a country the survey lacks", () => {
    expect(
      estimatePay({
        country: "GB",
        years: 0,
        bigCity: false,
        currentPay: null,
      }),
    ).toEqual({
      kind: "too-early",
    });
    expect(
      estimatePay({
        country: "XX",
        years: 4,
        bigCity: false,
        currentPay: null,
      }),
    ).toEqual({
      kind: "no-data",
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
    expect(rolePay("GB", 4, "Leeds")).toEqual({
      currency: "GBP",
      range: [band[0], band[2]],
    });
    expect(rolePay("XX", 4, null)).toBeNull();
  });
});

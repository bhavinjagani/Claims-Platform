import { describe, expect, it } from "vitest";
import { compactMoney, formatDate, isoDate, longMonth, money, plural, shortMonth } from "./format";

describe("money", () => {
  it("formats exact strings from the API", () => {
    expect(money("6588.13")).toBe("$6,588.13");
    expect(money("-100")).toBe("-$100.00");
  });
  it("compacts large amounts", () => {
    expect(compactMoney(1284)).toBe("$1,284");
    expect(compactMoney(12_900)).toBe("$12.9K");
    expect(compactMoney(104_782.69)).toBe("$105K");
    expect(compactMoney(1_200_000)).toBe("$1.2M");
    expect(compactMoney(0)).toBe("$0");
  });
});

describe("dates", () => {
  it("never shifts a calendar date with the time zone", () => {
    expect(formatDate("2026-12-26")).toBe("Dec 26, 2026");
    expect(formatDate("2026-01-01")).toBe("Jan 1, 2026");
    expect(formatDate(null)).toBe("—");
  });
  it("offsets across month and year ends", () => {
    expect(isoDate(14, new Date(2026, 11, 25))).toBe("2027-01-08");
    expect(isoDate(0, new Date(2026, 1, 3))).toBe("2026-02-03");
  });
  it("names months", () => {
    expect(shortMonth("2026-11")).toBe("Nov");
    expect(shortMonth("2026-01", true)).toBe("Jan 2026");
    expect(longMonth("2026-12")).toBe("December 2026");
  });
});

it("pluralizes", () => {
  expect(plural(1, "payment")).toBe("1 payment");
  expect(plural(3, "payment")).toBe("3 payments");
});

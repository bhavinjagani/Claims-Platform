import { describe, expect, it } from "vitest";
import { columnPath, niceStep } from "./chartMath";

describe("niceStep", () => {
  it("rounds to 1, 2, 2.5 or 5 times a power of ten", () => {
    expect(niceStep(99_078)).toBe(25_000); // the sample's November peak: 0, 25K, 50K, 75K, 100K
    expect(niceStep(400)).toBe(100);
    expect(niceStep(7)).toBe(2);
  });
  it("copes with an empty chart", () => {
    expect(niceStep(0)).toBe(1);
  });
});

describe("columnPath", () => {
  it("draws nothing for a zero month", () => {
    expect(columnPath(0, 24, 100, 100)).toBe("");
  });
  it("is square at the baseline and rounded at the data end", () => {
    const d = columnPath(10, 24, 200, 100);
    expect(d.startsWith("M10,200 V104")).toBe(true); // straight up from the baseline to just below the tip
    expect(d.endsWith("V200 Z")).toBe(true); // straight back down to the baseline
  });
  it("draws negative months (reversals) downwards", () => {
    expect(columnPath(0, 24, 100, 150)).toContain("V146");
  });
  it("never rounds more than the column is tall", () => {
    expect(columnPath(0, 24, 100, 98)).toContain("V100 Q0,98 2,98");
  });
});

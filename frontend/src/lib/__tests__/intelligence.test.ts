// Phase 4 — tests for the intelligence helpers (lib/intelligence.ts).
// These are the display-side rules: the backend owns the score, but
// the labels and shares shown on the risk page must match its bands.
import { describe, expect, it } from "vitest";
import {
  factorSharePercent,
  parseSkillsList,
  riskCategoryForScore,
  riskCategoryLabel,
  utilisationPercent,
} from "@/lib/intelligence";

describe("riskCategoryLabel", () => {
  it("labels all three categories", () => {
    expect(riskCategoryLabel("low")).toBe("Low Risk");
    expect(riskCategoryLabel("medium")).toBe("Medium Risk");
    expect(riskCategoryLabel("high")).toBe("High Risk");
  });
});

describe("riskCategoryForScore", () => {
  it("uses the 0-39 / 40-69 / 70-100 bands", () => {
    expect(riskCategoryForScore(0)).toBe("low");
    expect(riskCategoryForScore(39)).toBe("low");
    expect(riskCategoryForScore(40)).toBe("medium");
    expect(riskCategoryForScore(69)).toBe("medium");
    expect(riskCategoryForScore(70)).toBe("high");
    expect(riskCategoryForScore(100)).toBe("high");
  });
});

describe("factorSharePercent", () => {
  it("shares the score between factors", () => {
    // Plan §6.4 example: 38 total, overdue contributed 9 points.
    expect(factorSharePercent(9, 38)).toBe(24);
    expect(factorSharePercent(0, 38)).toBe(0);
  });

  it("is 0 when the score is 0", () => {
    expect(factorSharePercent(5, 0)).toBe(0);
  });
});

describe("utilisationPercent", () => {
  it("computes used capacity as a percent", () => {
    expect(utilisationPercent(20, 40)).toBe(50);
    expect(utilisationPercent(0, 40)).toBe(0);
    expect(utilisationPercent(40, 40)).toBe(100);
  });

  it("is 0 with no capacity", () => {
    expect(utilisationPercent(5, 0)).toBe(0);
  });
});

describe("parseSkillsList", () => {
  it("splits on commas and lowercases", () => {
    expect(parseSkillsList("React, Python ,  ")).toEqual(["react", "python"]);
    expect(parseSkillsList("")).toEqual([]);
  });
});

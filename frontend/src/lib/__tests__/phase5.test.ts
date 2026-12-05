// Phase 5 — tests for the pure Phase 5 helpers (lib/phase5.ts).
// The labelling is the safety-critical part: a rule-based plan must
// never be presented as AI output, so the label and the note are
// pinned down here.
import { describe, expect, it } from "vitest";
import {
  notificationTypeLabel,
  planSourceLabel,
  planSourceNote,
  sprintProgressPercent,
} from "@/lib/phase5";

describe("planSourceLabel", () => {
  it("labels a Gemini plan as AI-assisted", () => {
    expect(planSourceLabel("ai")).toBe("AI-assisted");
  });

  it("labels a rule-based plan as a fallback, never as AI", () => {
    expect(planSourceLabel("rule")).toBe("Rule-based fallback");
    expect(planSourceLabel("rule")).not.toContain("AI");
  });
});

describe("planSourceNote", () => {
  it("says the rule-based plan is not AI output", () => {
    expect(planSourceNote("rule")).toContain("not AI output");
  });

  it("says the AI plan was validated by the server", () => {
    expect(planSourceNote("ai")).toContain("checked by the server");
  });
});

describe("sprintProgressPercent", () => {
  it("returns 0 for an empty sprint, never NaN", () => {
    expect(sprintProgressPercent(0, 0)).toBe(0);
  });

  it("rounds to a whole percent", () => {
    expect(sprintProgressPercent(1, 4)).toBe(25);
    expect(sprintProgressPercent(2, 3)).toBe(67);
  });
});

describe("notificationTypeLabel", () => {
  it("labels the high-risk alert", () => {
    expect(notificationTypeLabel("high_risk")).toBe("High-risk alert");
  });

  it("labels a mention", () => {
    expect(notificationTypeLabel("comment_mention")).toBe("Mentioned in a comment");
  });
});

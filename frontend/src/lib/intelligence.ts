// Phase 4 — pure helpers for the intelligence pages.
//
// These are pure functions (no API calls) so they are unit-tested:
// the backend owns the score, but the frontend owns how the score
// is labelled and how a factor's share of the score is shown.
import type { RiskCategory } from "./types";

export function riskCategoryLabel(category: RiskCategory): string {
  return { low: "Low Risk", medium: "Medium Risk", high: "High Risk" }[category];
}

// The same bands the backend uses (docs/risk-engine.md): 0–39 Low,
// 40–69 Medium, 70–100 High. Used for display only — the backend's
// category is the source of truth.
export function riskCategoryForScore(score: number): RiskCategory {
  if (score <= 39) return "low";
  if (score <= 69) return "medium";
  return "high";
}

// What share of the total score one factor contributed, as a 0–100
// percentage of the score (not of 100 points). A 0 score has no shares.
export function factorSharePercent(contributionPoints: number, totalScore: number): number {
  if (totalScore <= 0) return 0;
  return Math.round((contributionPoints / totalScore) * 100);
}

// Utilisation as a whole percent for the workload table.
export function utilisationPercent(assignedHours: number, capacityHours: number): number {
  if (!capacityHours) return 0;
  return Math.round((assignedHours / capacityHours) * 100);
}

// "react, python" typed into a form field -> ["react", "python"].
export function parseSkillsList(input: string): string[] {
  return input
    .split(",")
    .map((s) => s.trim().toLowerCase())
    .filter((s) => s.length > 0);
}

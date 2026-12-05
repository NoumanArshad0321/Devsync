# DevSync 2.0 — Risk Engine (Phase 4)

**Rule-based and explainable only. No machine learning, no random
scores.** Every number below comes from real rows in the database at
the moment the analysis runs. If the database has no overdue tasks,
the overdue component is 0 — and the dashboard says so.

## Formula

```
Risk Score (0–100) =
    30 × OverdueRatio
  + 25 × BlockedRatio
  + 20 × WorkloadImbalance
  + 15 × SprintDeviation
  + 10 × DependencyDelay
```

Every component is normalised to 0–1. The weights add up to 100, so
the score is always between 0 and 100.

## How each component is measured

| Component | Measurement (from real rows) |
|---|---|
| OverdueRatio | Open tasks past their due date / all open tasks. No open tasks: 0. |
| BlockedRatio | Open tasks in Blocked status / all open tasks. No open tasks: 0. |
| WorkloadImbalance | Spread of utilisation across developers holding open tasks: highest utilisation − lowest utilisation, clamped to 0–1. Utilisation = assigned open hours / weekly capacity (from the developer's profile, default 40h). Fewer than two developers with open tasks: 0. |
| SprintDeviation | Planned vs actual completion of the active sprint (or the most recent sprint when none is active): 1 − (completed tasks / planned tasks). No sprint, or a sprint with no tasks: 0, with an honest explanation. |
| DependencyDelay | Dependencies whose target task is overdue or blocked / all dependencies in the project. No dependencies: 0. |

## Categories

| Score | Category |
|---|---|
| 0–39 | Low |
| 40–69 | Medium |
| 70–100 | High |

Weights and thresholds are configurable per organisation
(`RiskConfiguration`, via `GET/PATCH /organizations/{id}/risk-configuration/`,
org admin/manager only, weights must sum to 100). Changing them
affects **future** assessments only: every `RiskAssessment` stores
the weights and thresholds it was computed with in `snapshot_json`,
so history is never rewritten.

## Worked example (plan §6.4 — also a backend test)

A project with 20 active tasks: 6 overdue (0.30), 4 blocked (0.20),
workload imbalance 0.60, sprint deviation 0.50, dependency delay 0.40.

```
Score = 30×0.30 + 25×0.20 + 20×0.60 + 15×0.50 + 10×0.40
      = 9 + 5 + 12 + 7.5 + 4
      = 37.5 → 38/100, Medium
```

Scores round half-up (37.5 → 38, not Python's banker's rounding).

## What an assessment contains

Every `RiskAssessment` stores: the score, the category, one
`RiskFactor` row per factor (name, raw value in plain words such as
"6 of 20 open tasks overdue", ratio, contribution in points, and an
explanation), plus a plain-language **Detected problems** list and a
**Recommended actions** list. Problems and actions are derived from
the factors that actually contribute — a project with no overdue
tasks is never told it has an overdue problem. An empty project
scores 0 (Low) with the problem "No tasks in this project yet".

## Demo check

The seed data (`python manage.py seed_demo`) includes a deliberately
unhealthy project, **"Mobile App Launch"**: 7 of 9 open tasks overdue,
5 blocked, one developer at 40h/40h vs another at 2h/40h, and all 4
dependencies pointing at late tasks. It has NO sprint, so its sprint
deviation is still 0:

```
Score = 30×7/9 + 25×5/9 + 20×0.95 + 15×0 + 10×1
      = 23.33 + 13.89 + 19.00 + 0 + 10.00
      = 66.22 → 66/100, Medium
```

Run `POST /projects/{id}/risk/analyze/` on that project and check
the score is 66 — if it is not, the engine is wrong, not the doc.

The other seed project, **"Website Redesign"**, has an active sprint
("Sprint 1 — Beta", 1 of 4 tasks completed, deviation 0.75) — that
is the project to check the sprint factor on.

## Workload engine (for reference)

Suitability = 0.40 × SkillMatch + 0.35 × AvailableCapacity
+ 0.15 × PastOnTimeRate + 0.10 × CurrentLoadBalance.
SkillMatch is 0.5 (neutral) when the task names no skills;
PastOnTimeRate is 0.5 when the developer has fewer than 3 completed
tasks. A developer whose free hours are less than the task's estimate
is **excluded entirely** (capacity overflow is a hard filter, not a
low score). The engine only recommends — a manager's approval is
what creates the assignment.

"""
Rule-based risk engine (Phase 4) — explainable, deterministic, no ML.

Formula (IMPLEMENTATION_PLAN.md §6.3, also docs/risk-engine.md):
    Score = 30 x OverdueRatio + 25 x BlockedRatio
          + 20 x WorkloadImbalance + 15 x SprintDeviation
          + 10 x DependencyDelay
Every component is normalised to 0-1; weights add up to 100, so the
score is always 0-100. Categories: 0-39 Low, 40-69 Medium, 70-100 High.

How each component is measured from real database rows:
  * overdue    — overdue open tasks / all open tasks.
  * blocked    — blocked open tasks / all open tasks.
  * workload   — spread of utilisation across developers with open
                 tasks: (highest utilisation - lowest utilisation),
                 where utilisation = assigned open hours / weekly
                 capacity. One overloaded developer and one idle one
                 is the maximum imbalance (1.0); everyone equally
                 loaded is 0. Clamped to 0-1.
  * sprint     — planned vs actual completion of the project's
                 current sprint, or its most recent completed sprint
                 when none is active. Deviation = 1 - (completed /
                 planned) for the sprint's tasks. No sprint, or a
                 sprint with no tasks: 0, with an honest explanation.
                 (Phase 5: sprints now exist — see apps/sprints.)
  * dependency — dependencies whose target task is overdue or blocked
                 / all dependencies in the project. No dependencies: 0.

`compute_components` is pure-ish (it only reads the project) and
`compute_score` is fully pure, so both are easy to test with
hand-computed numbers — see apps/intelligence/tests.py.
"""
import math
from datetime import date
from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone

from apps.tasks.models import Task, TaskDependency

from .models import DEFAULT_LOW_MAX, DEFAULT_MEDIUM_MAX, RiskAssessment, RiskFactor

FACTOR_NAMES = {
    "overdue": "Overdue tasks",
    "blocked": "Blocked tasks",
    "workload": "Workload imbalance",
    "sprint": "Sprint completion deviation",
    "dependency": "Dependency delays",
}


def category_for_score(score, low_max=DEFAULT_LOW_MAX, medium_max=DEFAULT_MEDIUM_MAX):
    """0-39 Low, 40-69 Medium, 70-100 High (thresholds configurable)."""
    if score <= low_max:
        return RiskAssessment.CATEGORY_LOW
    if score <= medium_max:
        return RiskAssessment.CATEGORY_MEDIUM
    return RiskAssessment.CATEGORY_HIGH


def compute_score(components, weights):
    """Pure scoring: sum(weight x ratio), rounded half-up to an int.

    `components` maps factor key -> ratio 0-1; `weights` maps the same
    keys -> points. Example (plan §6.4): ratios 0.30/0.20/0.60/0.50/0.40
    with default weights give 37.5, which rounds to 38.
    """
    total = sum(weights[key] * max(0.0, min(1.0, float(components.get(key, 0)))) for key in weights)
    # Round half-up (37.5 -> 38), unlike Python's banker's rounding.
    return int(math.floor(total + 0.5))


def _utilisation_lines(project, open_tasks):
    """(lines, imbalance) — one line per developer with open tasks.

    Utilisation is assigned open hours / weekly capacity. Capacity
    comes from the user's profile (default 40h/week).
    """
    hours_by_user = {}
    for task in open_tasks:
        if task.assignee_id is not None:
            hours_by_user[task.assignee_id] = (
                hours_by_user.get(task.assignee_id, Decimal("0"))
                + (task.estimated_hours or Decimal("0"))
            )
    if len(hours_by_user) < 2:
        # One developer (or none) cannot be "imbalanced" against anyone.
        return [], 0.0
    lines, utils = [], []
    # Phase 6 — the old code fetched each user with a separate query
    # (one per developer). The assignees are already loaded on the
    # tasks (select_related in compute_components), so fetch all of
    # them — with their profiles — in one query instead.
    from django.contrib.auth import get_user_model

    users = {
        u.pk: u
        for u in get_user_model().objects.filter(pk__in=sorted(hours_by_user))
        .select_related("profile")
    }
    for user_id, hours in sorted(hours_by_user.items()):
        user = users.get(user_id)
        profile = getattr(user, "profile", None) if user else None
        capacity = getattr(profile, "capacity_hours_per_week", 40) or 40
        util = float(hours) / capacity
        utils.append(util)
        lines.append(
            f"{user.username if user else '?'} {float(hours):.1f}h / {capacity}h ({util:.0%})"
        )
    imbalance = max(0.0, min(1.0, max(utils) - min(utils)))
    return lines, imbalance


def _sprint_deviation(project):
    """(ratio, value, explanation) for the sprint factor (Phase 5).

    Deviation = 1 - (completed tasks / planned tasks) in the active
    sprint, or the most recent sprint when none is active. A sprint
    that is fully complete deviates 0; a sprint with nothing done
    deviates 1. No sprint at all, or a sprint with no tasks, is 0
    with an honest explanation — never a guessed number.
    """
    from django.apps import apps

    Sprint = apps.get_model("sprints", "Sprint")
    sprint = (
        Sprint.objects.filter(project=project, status="active").first()
        or Sprint.objects.filter(project=project).order_by("-created_at").first()
    )
    if sprint is None:
        return 0.0, "No sprint data yet", (
            "This project has no sprints yet, so sprint deviation is 0. "
            "Create a sprint to measure it."
        )
    # Phase 6 — one aggregate query for both numbers (the old code
    # called task_count, completed_task_count and progress_percent,
    # each of which ran its own COUNT).
    total, done = sprint.task_counts()
    if total == 0:
        return 0.0, f"Sprint '{sprint.name}' has no tasks yet", (
            f"Sprint '{sprint.name}' has no tasks, so its deviation cannot "
            "be measured and contributes 0."
        )
    ratio = 1.0 - (done / total)
    return (
        ratio,
        f"Sprint '{sprint.name}': {done} of {total} tasks completed",
        f"Sprint '{sprint.name}' is {done}/{total} complete "
        f"({round(done / total * 100)}%) — the rest is behind plan.",
    )


def compute_components(project):
    """Measure all five components from the project's real rows."""
    today = timezone.now().date()
    open_tasks = list(
        project.tasks.exclude(status=Task.STATUS_COMPLETED)
        .select_related("assignee")
    )
    open_count = len(open_tasks)

    overdue_tasks = [t for t in open_tasks if t.due_date is not None and t.due_date < today]
    overdue_ratio = len(overdue_tasks) / open_count if open_count else 0.0

    blocked_tasks = [t for t in open_tasks if t.status == Task.STATUS_BLOCKED]
    blocked_ratio = len(blocked_tasks) / open_count if open_count else 0.0

    util_lines, imbalance = _utilisation_lines(project, open_tasks)

    # Phase 5 — real sprint deviation. Prefer the active sprint; if
    # there is none, use the most recently created sprint (usually the
    # last completed one). No sprint, or a sprint with no tasks: 0.
    sprint_ratio, sprint_value, sprint_explanation = _sprint_deviation(project)

    dependencies = list(
        TaskDependency.objects.filter(task__project=project)
        .select_related("depends_on_task")
    )
    delayed = [
        d for d in dependencies
        if d.depends_on_task.status == Task.STATUS_BLOCKED
        or (
            d.depends_on_task.due_date is not None
            and d.depends_on_task.due_date < today
            and d.depends_on_task.status != Task.STATUS_COMPLETED
        )
    ]
    dependency_ratio = len(delayed) / len(dependencies) if dependencies else 0.0

    return {
        "overdue": {
            "ratio": overdue_ratio,
            "value": f"{len(overdue_tasks)} of {open_count} open tasks overdue"
            if open_count else "No open tasks",
            "explanation": (
                f"{len(overdue_tasks)} open task(s) are past their due date."
                if open_count else "There are no open tasks, so nothing can be overdue."
            ),
        },
        "blocked": {
            "ratio": blocked_ratio,
            "value": f"{len(blocked_tasks)} of {open_count} open tasks blocked"
            if open_count else "No open tasks",
            "explanation": (
                f"{len(blocked_tasks)} open task(s) are stuck in Blocked status."
                if open_count else "There are no open tasks, so nothing can be blocked."
            ),
        },
        "workload": {
            "ratio": imbalance,
            "value": "; ".join(util_lines) if util_lines else "Fewer than two developers have open tasks",
            "explanation": (
                "Utilisation is spread unevenly: the most-loaded developer "
                "carries much more than the least-loaded one."
                if imbalance >= 0.5 else
                "Workload is fairly evenly spread across developers."
                if util_lines else
                "Workload imbalance cannot be measured with fewer than two developers holding open tasks."
            ),
        },
        "sprint": {
            "ratio": sprint_ratio,
            "value": sprint_value,
            "explanation": sprint_explanation,
        },
        "dependency": {
            "ratio": dependency_ratio,
            "value": f"{len(delayed)} of {len(dependencies)} dependencies delayed"
            if dependencies else "No dependencies",
            "explanation": (
                f"{len(delayed)} dependenc(ies) point at tasks that are overdue or blocked, "
                "so other work is waiting on them."
                if dependencies else "There are no task dependencies, so nothing can be delayed by one."
            ),
        },
    }


def build_problems_and_actions(components, weights, score):
    """Plain-language problems + actions, from the biggest contributors.

    Only factors that actually contribute are mentioned — a project
    with no overdue tasks is never told it has an overdue problem.
    """
    problems, actions = [], []
    overdue = components["overdue"]["ratio"]
    blocked = components["blocked"]["ratio"]
    workload = components["workload"]["ratio"]
    dependency = components["dependency"]["ratio"]

    if score == 0 and components["overdue"]["value"] == "No open tasks":
        problems.append("No tasks in this project yet — there is nothing to measure risk from.")
        actions.append("Add tasks with due dates and estimates so risk can be measured.")
        return problems, actions

    if overdue >= 0.2:
        problems.append(f"{components['overdue']['value']} — work is slipping past its deadlines.")
        actions.append("Review upcoming deadlines and reassign or reschedule overdue work.")
    if blocked >= 0.2:
        problems.append(f"{components['blocked']['value']} — work is stuck waiting.")
        actions.append("Resolve blocked dependencies before starting new work.")
    if workload >= 0.5:
        problems.append("Two or more developers have very uneven workloads.")
        actions.append("Redistribute pending tasks from the most-loaded developer.")
    sprint = components["sprint"]["ratio"]
    if sprint >= 0.5:
        problems.append(f"{components['sprint']['value']} — the sprint is behind plan.")
        actions.append("Review the sprint scope: move unfinished work to the next sprint or unblock it.")
    if dependency >= 0.5:
        problems.append(f"{components['dependency']['value']} — waiting work is piling up behind late tasks.")
        actions.append("Unblock the tasks other tasks depend on first.")
    if not problems:
        problems.append("No major risk signals: deadlines, workload and dependencies look healthy.")
        actions.append("Keep monitoring — re-run the analysis when tasks change.")
    return problems, actions


def analyze_project(project, user, config=None):
    """Run the full analysis and store it (assessment + factor rows).

    `config` is the organisation's RiskConfiguration (or None for the
    defaults). The weights/thresholds used are frozen into
    snapshot_json, so changing the config later never rewrites history.
    """
    from .models import RiskConfiguration

    if config is None:
        config = RiskConfiguration.objects.filter(
            organization=project.organization
        ).first()
    weights = config.weights_dict() if config else {
        "overdue": 30, "blocked": 25, "workload": 20, "sprint": 15, "dependency": 10,
    }
    low_max = config.low_max if config else DEFAULT_LOW_MAX
    medium_max = config.medium_max if config else DEFAULT_MEDIUM_MAX

    components = compute_components(project)
    ratios = {key: data["ratio"] for key, data in components.items()}
    score = compute_score(ratios, weights)
    category = category_for_score(score, low_max, medium_max)
    problems, actions = build_problems_and_actions(components, weights, score)

    assessment = RiskAssessment.objects.create(
        project=project,
        score=score,
        category=category,
        computed_by=user,
        snapshot_json={
            "weights": weights,
            "low_max": low_max,
            "medium_max": medium_max,
            "ratios": ratios,
            "problems": problems,
            "recommended_actions": actions,
        },
    )
    for key, data in components.items():
        RiskFactor.objects.create(
            assessment=assessment,
            factor_key=key,
            factor_name=FACTOR_NAMES[key],
            value=data["value"],
            ratio=data["ratio"],
            contribution_points=round(weights[key] * data["ratio"], 2),
            explanation=data["explanation"],
        )
    return assessment

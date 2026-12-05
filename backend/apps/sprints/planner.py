"""
AI sprint planner (Phase 5) — Gemini first, rule-based fallback.

Honesty rules (IMPLEMENTATION_PLAN.md §9):
  * The context sent to Gemini is ONLY real project data: pending
    tasks with estimates/priorities/dependencies, developers with
    capacities and current loads, and the last sprint's completion.
    No invented tasks, no invented developers.
  * The LLM's answer is VALIDATED before anyone sees it as a plan:
    every recommended task must exist and be pending, every
    assignment must fit the developer's free capacity, and a task
    whose dependency is neither completed nor in the plan is dropped
    with a reason. Invalid items are dropped, never silently fixed
    into something the model did not mean.
  * If Gemini is unavailable (no key, quota, timeout, bad answer),
    the rule-based planner runs instead and the plan is labelled
    "rule" — never presented as AI output.
  * Gemini is called through its plain REST endpoint with `requests`
    (no Google SDK). The API key is sent in the `x-goog-api-key`
    header, never in a URL or a log. Tests mock this call — they
    never touch the real Gemini API.
"""
import json
import logging
from decimal import Decimal

import requests
from django.conf import settings

from apps.intelligence.workload import candidate_stats
from apps.projects.models import ProjectMember
from apps.tasks.models import Task, TaskDependency

logger = logging.getLogger(__name__)

PRIORITY_WEIGHT = {"critical": 4, "high": 3, "medium": 2, "low": 1}


class PlannerError(Exception):
    """Gemini (or its answer) could not be used — fall back to rules."""


def build_context(project, goals="", duration_days=14, developer_ids=None):
    """The real data the planner may use. Nothing else is sent anywhere."""
    pending = list(
        project.tasks.filter(status__in=[Task.STATUS_BACKLOG, Task.STATUS_TODO])
        .select_related("assignee")
        .order_by("-priority", "due_date", "created_at")
    )
    # A pending task already in an active sprint is not "available".
    from .models import SprintTask

    in_active_sprint = set(
        SprintTask.objects.filter(
            sprint__project=project, sprint__status="active"
        ).values_list("task_id", flat=True)
    )
    pending = [t for t in pending if t.id not in in_active_sprint]

    members = ProjectMember.objects.filter(
        project=project, role=ProjectMember.ROLE_DEVELOPER
    ).select_related("user")
    if developer_ids:
        members = [m for m in members if m.user_id in set(developer_ids)]
    developers = []
    for member in members:
        stats = candidate_stats(member.user, project)
        developers.append({
            "user_id": member.user.id,
            "username": member.user.username,
            "skills": stats["skills"],
            "capacity_hours": stats["capacity_hours"],
            "available_hours": stats["available_hours"],
            "open_task_count": stats["open_task_count"],
        })

    dependencies = [
        {"task_id": d.task_id, "depends_on_task_id": d.depends_on_task_id}
        for d in TaskDependency.objects.filter(task__project=project)
    ]
    completed_ids = set(
        project.tasks.filter(status=Task.STATUS_COMPLETED).values_list("id", flat=True)
    )
    last_sprint = project.sprints.order_by("-created_at").first()
    last_completion = None
    if last_sprint is not None and last_sprint.task_count:
        last_completion = last_sprint.progress_percent

    return {
        "project_id": project.id,
        "project_name": project.name,
        "goals": goals,
        "duration_days": duration_days,
        "pending_tasks": [
            {
                "id": t.id,
                "title": t.title,
                "priority": t.priority,
                "estimated_hours": float(t.estimated_hours or 0),
                "due_date": str(t.due_date) if t.due_date else None,
                "assignee_id": t.assignee_id,
            }
            for t in pending
        ],
        "developers": developers,
        "dependencies": dependencies,
        "completed_task_ids": sorted(completed_ids),
        "last_sprint_completion_percent": last_completion,
    }


def _dependency_map(context):
    """task_id -> set of task ids it depends on."""
    deps = {}
    for d in context["dependencies"]:
        deps.setdefault(d["task_id"], set()).add(d["depends_on_task_id"])
    return deps


def rule_based_plan(context):
    """Greedy planner: priority first, dependencies first, capacity fit.

    Tasks are taken in priority order; a task is only taken when its
    dependencies are completed or already taken, and it goes to the
    developer with the most free hours left who can still fit it.
    Tasks nobody can fit are listed as unassigned with the reason.
    """
    deps = _dependency_map(context)
    completed = set(context["completed_task_ids"])
    pending = sorted(
        context["pending_tasks"],
        key=lambda t: (-PRIORITY_WEIGHT.get(t["priority"], 1), t["title"]),
    )
    free = {d["user_id"]: float(d["available_hours"]) for d in context["developers"]}
    skills = {d["user_id"]: {s.lower() for s in d["skills"]} for d in context["developers"]}
    assignments, taken, unassigned = [], set(), []
    for task in pending:
        needed = set(deps.get(task["id"], set()))
        if not needed <= (completed | taken):
            unassigned.append({
                "task_id": task["id"],
                "reason": "A dependency is not completed and is not in this plan.",
            })
            continue
        est = float(task["estimated_hours"] or 0)
        # Prefer a developer whose skills match the task title, then
        # the one with the most free hours left.
        candidates = [uid for uid, hours in free.items() if hours >= est]
        if not candidates:
            unassigned.append({
                "task_id": task["id"],
                "reason": "No developer has enough free hours for this task.",
            })
            continue
        title_words = set(task["title"].lower().split())
        candidates.sort(key=lambda uid: (
            -len(skills.get(uid, set()) & title_words),
            -free[uid],
        ))
        chosen = candidates[0]
        free[chosen] -= est
        taken.add(task["id"])
        assignments.append({
            "task_id": task["id"],
            "developer_id": chosen,
            "estimated_hours": est,
        })
    objectives = []
    if context["goals"]:
        objectives.append(context["goals"])
    objectives.append(
        f"Complete {len(assignments)} task(s) in {context['duration_days']} days."
    )
    blockers = [
        f"Task {u['task_id']} is unassigned: {u['reason']}" for u in unassigned
    ]
    return {
        "objectives": objectives,
        "assignments": assignments,
        "blockers": blockers,
        "unassigned": unassigned,
        "dropped": [],
        "workload": {
            str(uid): round(
                float(next(d["available_hours"] for d in context["developers"] if d["user_id"] == uid)) - free[uid], 2
            )
            for uid in free
        },
    }


def _gemini_prompt(context):
    """Ask for JSON only, with the real ids as the only allowed values."""
    task_lines = "\n".join(
        f"- id {t['id']}: \"{t['title']}\" priority {t['priority']} "
        f"estimated {t['estimated_hours']}h due {t['due_date']}"
        for t in context["pending_tasks"]
    )
    dev_lines = "\n".join(
        f"- id {d['user_id']}: {d['username']} skills {', '.join(d['skills']) or 'none'} "
        f"free {d['available_hours']}h of {d['capacity_hours']}h"
        for d in context["developers"]
    )
    return (
        "You are a sprint planning assistant. Plan one sprint using ONLY "
        "the tasks and developers listed below. Reply with JSON only, no "
        "other text, in exactly this shape:\n"
        '{"objectives": ["..."], "assignments": [{"task_id": 1, '
        '"developer_id": 2, "estimated_hours": 5}], '
        '"blockers": ["..."]}\n'
        f"Goals: {context['goals'] or '(none given)'}\n"
        f"Sprint length: {context['duration_days']} days\n"
        "Pending tasks:\n" + (task_lines or "(none)") + "\n"
        "Developers (free hours are the maximum each can take):\n"
        + (dev_lines or "(none)") + "\n"
        "Rules: use only the task ids and developer ids above; never "
        "assign more hours to a developer than their free hours; "
        "prefer high-priority tasks and tasks due soonest."
    )


def gemini_plan(context):
    """Call Gemini and return its parsed JSON plan, or raise PlannerError."""
    api_key = settings.GEMINI_API_KEY
    if not api_key:
        raise PlannerError("No Gemini API key is configured.")
    model = settings.GEMINI_MODEL or "gemini-2.5-flash"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "contents": [{"parts": [{"text": _gemini_prompt(context)}]}],
        "generationConfig": {"temperature": 0.2},
    }
    try:
        response = requests.post(
            url,
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json=payload,
            timeout=30,
        )
    except requests.RequestException as exc:
        raise PlannerError(f"Gemini request failed: {exc}") from exc
    if response.status_code != 200:
        raise PlannerError(f"Gemini returned HTTP {response.status_code}.")
    try:
        text = response.json()["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise PlannerError("Gemini returned an unexpected response shape.") from exc
    text = text.strip()
    if text.startswith("```"):
        # Strip a ```json ... ``` fence if the model added one.
        text = text.strip("`").strip()
        if text.lower().startswith("json"):
            text = text[4:].strip()
    try:
        plan = json.loads(text)
    except ValueError as exc:
        raise PlannerError("Gemini did not return valid JSON.") from exc
    if not isinstance(plan, dict) or "assignments" not in plan:
        raise PlannerError("Gemini plan is missing its assignments.")
    return plan


def validate_plan(raw_plan, context):
    """Check a plan (AI or rule-based) against the real data.

    Drops: tasks that do not exist / are not pending, assignments to
    people who are not developers on this project, assignments that
    would push a developer over their free hours, and tasks whose
    dependency is neither completed nor in the plan. Every drop is
    recorded in `dropped` so the manager sees what was removed and why.
    """
    pending_ids = {t["id"] for t in context["pending_tasks"]}
    estimates = {t["id"]: float(t["estimated_hours"] or 0) for t in context["pending_tasks"]}
    free = {d["user_id"]: float(d["available_hours"]) for d in context["developers"]}
    deps = _dependency_map(context)
    completed = set(context["completed_task_ids"])

    assignments, dropped, taken = [], [], set()
    for item in raw_plan.get("assignments", []) or []:
        task_id = item.get("task_id")
        dev_id = item.get("developer_id")
        if task_id not in pending_ids:
            dropped.append({"task_id": task_id, "reason": "Task does not exist or is not pending."})
            continue
        if task_id in taken:
            dropped.append({"task_id": task_id, "reason": "Task was assigned twice in the plan."})
            continue
        if dev_id not in free:
            dropped.append({"task_id": task_id, "reason": "Assigned developer is not on this project."})
            continue
        est = float(item.get("estimated_hours") or estimates.get(task_id, 0))
        if est > free[dev_id]:
            dropped.append({
                "task_id": task_id,
                "reason": f"Would exceed {dev_id}'s free hours ({free[dev_id]}h left).",
            })
            continue
        needed = set(deps.get(task_id, set()))
        if not needed <= (completed | taken):
            dropped.append({
                "task_id": task_id,
                "reason": "A dependency is not completed and is not in this plan.",
            })
            continue
        free[dev_id] -= est
        taken.add(task_id)
        assignments.append({
            "task_id": task_id, "developer_id": dev_id, "estimated_hours": est,
        })

    unassigned = [
        {"task_id": t["id"], "reason": "Not included in the plan."}
        for t in context["pending_tasks"] if t["id"] not in taken
    ]
    objectives = [str(o) for o in (raw_plan.get("objectives") or [])][:5]
    if context["goals"] and context["goals"] not in objectives:
        objectives.insert(0, context["goals"])
    blockers = [str(b) for b in (raw_plan.get("blockers") or [])][:10]
    for drop in dropped:
        blockers.append(f"Task {drop['task_id']} was dropped from the plan: {drop['reason']}")
    return {
        "objectives": objectives,
        "assignments": assignments,
        "blockers": blockers,
        "unassigned": unassigned,
        "dropped": dropped,
        "workload": {
            str(uid): round(
                float(next(d["available_hours"] for d in context["developers"] if d["user_id"] == uid)) - free[uid], 2
            )
            for uid in free
        },
    }


def make_plan(project, goals="", duration_days=14, developer_ids=None):
    """Plan a sprint: Gemini first, rule-based fallback on any failure.

    Returns (plan_dict, source) where source is "ai" or "rule".
    The source is the honest label the UI shows — a fallback plan is
    never presented as AI output.
    """
    context = build_context(project, goals=goals, duration_days=duration_days, developer_ids=developer_ids)
    try:
        raw = gemini_plan(context)
        return validate_plan(raw, context), "ai"
    except PlannerError as exc:
        logger.info("Gemini planner unavailable (%s); using rule-based fallback.", exc)
        return validate_plan(rule_based_plan(context), context), "rule"

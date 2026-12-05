"""
Workload recommendation engine (Phase 4) — recommends, never assigns.

Suitability (IMPLEMENTATION_PLAN.md §7.1):
    0.40 x SkillMatch + 0.35 x AvailableCapacity
  + 0.15 x PastOnTimeRate + 0.10 x CurrentLoadBalance

  * SkillMatch — how many of the task's required skills the developer
    has (0.5 neutral when the task names no skills, so a skill-less
    task does not punish anyone).
  * AvailableCapacity — 1 - (assigned open hours / weekly capacity),
    clamped to 0-1. A developer with no free hours scores 0 here.
  * PastOnTimeRate — completed tasks finished on time / completed
    tasks, from real history. Fewer than 3 completed tasks: 0.5
    neutral, because one late task should not brand a new developer.
  * CurrentLoadBalance — fewer open tasks scores higher, relative to
    the busiest candidate (1 - open / max_open).

Capacity overflow is a hard filter, not a low score: a developer
whose free hours are less than the task's estimate is EXCLUDED from
the recommendations entirely, and listed as excluded with the reason.
"""
from decimal import Decimal

from django.db.models import Sum

from apps.tasks.models import Task


def _words(text):
    """Lowercase words from a title/description, for skill matching."""
    import re

    return set(re.findall(r"[a-z][a-z0-9+#.]*", (text or "").lower()))


def required_skills_for_task(task, all_skills):
    """Skills a task needs, guessed from its own text.

    A skill counts as required when it appears in the task title or
    description. This only ever matches skills that exist in the team
    (the union of all members' profile skills), so random words in a
    title can never become a "required skill".
    """
    text_words = _words(f"{task.title} {task.description}")
    return sorted(s for s in all_skills if s.lower() in text_words)


def candidate_stats(user, project):
    """Real workload numbers for one project member."""
    profile = getattr(user, "profile", None)
    capacity = getattr(profile, "capacity_hours_per_week", 40) or 40
    skills = list(getattr(profile, "skills", []) or [])

    open_tasks = Task.objects.filter(
        project=project, assignee=user
    ).exclude(status=Task.STATUS_COMPLETED)
    assigned_hours = open_tasks.aggregate(total=Sum("estimated_hours"))["total"] or Decimal("0")
    available_hours = Decimal(str(capacity)) - assigned_hours

    completed = Task.objects.filter(
        project=project, assignee=user, status=Task.STATUS_COMPLETED
    )
    completed_count = completed.count()
    on_time = 0
    for task in completed:
        # No due date counts as on time: there was no deadline to miss.
        if task.due_date is None:
            on_time += 1
        elif task.completed_at and task.completed_at.date() <= task.due_date:
            on_time += 1

    return {
        "user": user,
        "skills": skills,
        "capacity_hours": capacity,
        "open_task_count": open_tasks.count(),
        "assigned_hours": float(assigned_hours),
        "available_hours": float(available_hours),
        "completed_count": completed_count,
        "on_time_count": on_time,
    }


def suitability(stats, required_skills, max_open_count):
    """Score one candidate (0-1) and return the breakdown."""
    user_skills = {s.lower() for s in stats["skills"]}
    if required_skills:
        wanted = {s.lower() for s in required_skills}
        skill_match = len(wanted & user_skills) / len(wanted)
    else:
        skill_match = 0.5  # No skills named: neutral, punishes nobody.

    # Clamp: over 100% utilisation is 0 free capacity, never negative.
    available_capacity = max(0.0, min(1.0, stats["available_hours"] / stats["capacity_hours"]))
    if stats["completed_count"] >= 3:
        on_time_rate = stats["on_time_count"] / stats["completed_count"]
    else:
        on_time_rate = 0.5  # Too little history to judge: neutral.
    if max_open_count > 0:
        load_balance = 1.0 - (stats["open_task_count"] / max_open_count)
    else:
        load_balance = 1.0

    score = (
        0.40 * skill_match
        + 0.35 * available_capacity
        + 0.15 * on_time_rate
        + 0.10 * load_balance
    )
    return {
        "suitability": round(score, 4),
        "skill_match": round(skill_match, 4),
        "available_capacity": round(available_capacity, 4),
        "on_time_rate": round(on_time_rate, 4),
        "load_balance": round(load_balance, 4),
    }


def rank_candidates(project, task=None, title="", estimated_hours=Decimal("0"), required_skills=None):
    """Rank the project's members for a task. Returns (top3, excluded).

    `task` is an existing Task, or None for a new task described by
    `title` / `estimated_hours` / `required_skills`.
    """
    from apps.projects.models import ProjectMember

    members = list(
        # Only developers are recommended: the project manager runs
        # the team, they are not a candidate to take the task.
        ProjectMember.objects.filter(project=project, role="developer")
        .select_related("user")
    )
    all_skills = set()
    stats_by_user = {}
    for member in members:
        stats = candidate_stats(member.user, project)
        stats_by_user[member.user_id] = stats
        all_skills.update(stats["skills"])

    if required_skills is None:
        if task is not None:
            required_skills = required_skills_for_task(task, all_skills)
        else:
            # Match the typed title against the team's real skills.
            required_skills = sorted(
                s for s in all_skills if s.lower() in _words(title)
            )

    estimated = float(estimated_hours or 0)
    max_open = max((s["open_task_count"] for s in stats_by_user.values()), default=0)

    ranked, excluded = [], []
    for member in members:
        stats = stats_by_user[member.user_id]
        # Hard filter: never recommend someone who cannot fit the task
        # in their free hours, however good the skill match is.
        if estimated > 0 and stats["available_hours"] < estimated:
            excluded.append({
                "user_id": member.user_id,
                "username": member.user.username,
                "reason": (
                    f"Only {stats['available_hours']:.1f}h free, "
                    f"but the task needs {estimated:.1f}h."
                ),
            })
            continue
        scores = suitability(stats, required_skills, max_open)
        matched = sorted({s for s in required_skills if s.lower() in {x.lower() for x in stats["skills"]}})
        ranked.append({
            "user_id": member.user_id,
            "username": member.user.username,
            "skills": stats["skills"],
            "matched_skills": matched,
            "open_task_count": stats["open_task_count"],
            "assigned_hours": stats["assigned_hours"],
            "capacity_hours": stats["capacity_hours"],
            "available_hours": stats["available_hours"],
            "completed_count": stats["completed_count"],
            "on_time_count": stats["on_time_count"],
            **scores,
            "explanation": (
                f"{'Matches ' + ', '.join(matched) if matched else 'No skill match'}, "
                f"{stats['available_hours']:.1f}h free this week, "
                f"{stats['open_task_count']} open task(s)."
            ),
        })
    ranked.sort(key=lambda r: r["suitability"], reverse=True)
    return ranked[:3], excluded

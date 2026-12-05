"""
Build the project report PDF (Phase 5) with ReportLab.

Layout: title + date, project overview, completion table, risk
score + factor table (from the SAME RiskAssessment the dashboard
shows — never a fresh, different number), workload bar chart,
sprint progress, requirement traceability summary, blockers and
recommended actions. Everything is read from real rows at build
time; a project with no data gets honest "none yet" lines, not
invented numbers.
"""
import io

from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.platypus import (
    Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

from apps.intelligence.models import RiskAssessment
from apps.projects.models import ProjectMember
from apps.tasks.models import Task


def _workload_chart(rows):
    """Horizontal bars: assigned hours vs capacity, per developer.

    `rows` is a list of (username, assigned_hours, capacity_hours).
    Drawn with ReportLab shapes — no matplotlib needed.
    """
    width, bar_h, gap = 420, 14, 26
    height = max(30, len(rows) * gap + 10)
    drawing = Drawing(width, height)
    max_hours = max([r[2] for r in rows] + [1])
    for i, (username, assigned, capacity) in enumerate(rows):
        y = height - (i + 1) * gap + 6
        drawing.add(String(0, y + 3, str(username)[:18], fontSize=9))
        bar_x = 90
        bar_w = 220
        # Capacity bar (light) with the assigned part overlaid (dark).
        drawing.add(Rect(bar_x, y, bar_w, bar_h, fillColor=colors.HexColor("#e4e4e7"), strokeColor=None))
        fill = bar_w * min(1.0, (assigned / max_hours)) if max_hours else 0
        drawing.add(Rect(bar_x, y, fill, bar_h, fillColor=colors.HexColor("#18181b"), strokeColor=None))
        drawing.add(String(bar_x + bar_w + 8, y + 3, f"{assigned:.1f}h / {capacity}h", fontSize=9))
    return drawing


def build_report_pdf(project):
    """Return (pdf_bytes, risk_assessment_or_None)."""
    styles = getSampleStyleSheet()
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, pageCompression=0,
        title=f"DevSync report — {project.name}",
        author="DevSync 2.0",
    )
    story = []
    today = timezone.now().date()
    story.append(Paragraph(f"DevSync — {project.name}", styles["Title"]))
    story.append(Paragraph(
        f"Project report · generated {today} · status: {project.status}",
        styles["Normal"],
    ))
    story.append(Spacer(1, 6 * mm))
    if project.description:
        story.append(Paragraph(project.description, styles["Normal"]))
        story.append(Spacer(1, 4 * mm))

    tasks = list(project.tasks.select_related("assignee"))
    total = len(tasks)
    completed = [t for t in tasks if t.status == Task.STATUS_COMPLETED]
    pending = total - len(completed)
    overdue = [t for t in tasks if t.is_overdue]
    blocked = [t for t in tasks if t.status == Task.STATUS_BLOCKED]
    progress = round(len(completed) / total * 100) if total else 0

    story.append(Paragraph("Overview", styles["Heading2"]))
    story.append(Table(
        [
            ["Total tasks", str(total)],
            ["Completed", str(len(completed))],
            ["Pending", str(pending)],
            ["Overdue", str(len(overdue))],
            ["Blocked", str(len(blocked))],
            ["Overall completion", f"{progress}%"],
        ],
        colWidths=[120 * mm, 40 * mm],
        style=TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d4d4d8")),
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f4f4f5")),
        ]),
    ))

    # Risk — the SAME assessment the dashboard shows.
    assessment = (
        RiskAssessment.objects.filter(project=project)
        .prefetch_related("factors").first()
    )
    story.append(Paragraph("Risk analysis", styles["Heading2"]))
    if assessment is None:
        story.append(Paragraph(
            "No risk analysis has been run for this project yet.",
            styles["Normal"],
        ))
    else:
        story.append(Paragraph(
            f"Risk assessment #{assessment.id}: {assessment.score}/100 "
            f"({assessment.get_category_display()}) — rule-based, "
            f"computed {assessment.created_at:%Y-%m-%d %H:%M}.",
            styles["Normal"],
        ))
        factor_rows = [["Factor", "Value", "Points"]]
        for factor in assessment.factors.all():
            factor_rows.append([
                factor.factor_name, factor.value, f"+{factor.contribution_points}",
            ])
        story.append(Table(
            factor_rows, colWidths=[55 * mm, 75 * mm, 30 * mm],
            style=TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d4d4d8")),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f4f4f5")),
            ]),
        ))
        for problem in assessment.problems:
            story.append(Paragraph(f"• {problem}", styles["Normal"]))

    # Workload distribution.
    story.append(Paragraph("Workload distribution", styles["Heading2"]))
    rows = []
    for member in ProjectMember.objects.filter(project=project).select_related("user"):
        assigned = sum(
            float(t.estimated_hours or 0)
            for t in tasks
            if t.assignee_id == member.user_id and t.status != Task.STATUS_COMPLETED
        )
        capacity = getattr(member.user.profile, "capacity_hours_per_week", 40) or 40
        rows.append((member.user.username, assigned, capacity))
    if rows:
        story.append(_workload_chart(rows))
    else:
        story.append(Paragraph("No project members yet.", styles["Normal"]))

    # Sprints.
    story.append(Paragraph("Sprints", styles["Heading2"]))
    sprints = list(project.sprints.all())
    if not sprints:
        story.append(Paragraph("No sprints yet.", styles["Normal"]))
    for sprint in sprints:
        story.append(Paragraph(
            f"{sprint.name} — {sprint.status} · {sprint.completed_task_count} of "
            f"{sprint.task_count} tasks completed ({sprint.progress_percent}%)",
            styles["Normal"],
        ))

    # Requirement traceability.
    story.append(Paragraph("Requirement traceability", styles["Heading2"]))
    requirements = list(project.requirements.all())
    if not requirements:
        story.append(Paragraph("No requirements yet.", styles["Normal"]))
    else:
        implemented = sum(1 for r in requirements if r.is_implemented)
        orphans = [r.req_id for r in requirements if r.is_orphan]
        story.append(Paragraph(
            f"{implemented} of {len(requirements)} requirements implemented "
            f"({round(implemented / len(requirements) * 100)}%).",
            styles["Normal"],
        ))
        if orphans:
            story.append(Paragraph(
                "Requirements without linked tasks: " + ", ".join(orphans) + ".",
                styles["Normal"],
            ))

    # Blockers + recommended actions.
    story.append(Paragraph("Blockers", styles["Heading2"]))
    if blocked:
        for task in blocked:
            story.append(Paragraph(f"• {task.title}", styles["Normal"]))
    else:
        story.append(Paragraph("No blocked tasks.", styles["Normal"]))
    story.append(Paragraph("Recommended actions", styles["Heading2"]))
    actions = assessment.recommended_actions if assessment else []
    if actions:
        for action in actions:
            story.append(Paragraph(f"• {action}", styles["Normal"]))
    else:
        story.append(Paragraph("No recommended actions yet.", styles["Normal"]))

    doc.build(story)
    return buffer.getvalue(), assessment

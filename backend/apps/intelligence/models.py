"""
Intelligence models (Phase 4) — rule-based only, no ML.

  * RiskConfiguration: the risk weights and category thresholds for
    one organisation. Changing them affects FUTURE assessments only;
    every RiskAssessment stores the weights it was computed with in
    snapshot_json, so history is never rewritten.
  * RiskAssessment + RiskFactor: one computed score, plus one row per
    factor explaining WHY. The factor rows ARE the explanation — the
    frontend renders them directly, it never re-derives them.
  * WorkloadRecommendation: one suggested developer for one task.
    Status starts as "pending". Only a manager approving it creates
    the assignment; the engine itself never assigns anyone.
"""
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

# The plan's default weights (IMPLEMENTATION_PLAN.md §6.3).
DEFAULT_WEIGHTS = {
    "overdue": 30,
    "blocked": 25,
    "workload": 20,
    "sprint": 15,
    "dependency": 10,
}
DEFAULT_LOW_MAX = 39   # 0–39 Low
DEFAULT_MEDIUM_MAX = 69  # 40–69 Medium, 70–100 High


class RiskConfiguration(models.Model):
    organization = models.OneToOneField(
        "accounts.Organization", on_delete=models.CASCADE, related_name="risk_configuration"
    )
    weight_overdue = models.PositiveIntegerField(default=DEFAULT_WEIGHTS["overdue"])
    weight_blocked = models.PositiveIntegerField(default=DEFAULT_WEIGHTS["blocked"])
    weight_workload = models.PositiveIntegerField(default=DEFAULT_WEIGHTS["workload"])
    weight_sprint = models.PositiveIntegerField(default=DEFAULT_WEIGHTS["sprint"])
    weight_dependency = models.PositiveIntegerField(default=DEFAULT_WEIGHTS["dependency"])
    low_max = models.PositiveIntegerField(default=DEFAULT_LOW_MAX)
    medium_max = models.PositiveIntegerField(default=DEFAULT_MEDIUM_MAX)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        # Weights are points out of 100, so they must add up to 100 —
        # otherwise the score could never reach 100 (or could exceed it).
        total = (
            self.weight_overdue + self.weight_blocked + self.weight_workload
            + self.weight_sprint + self.weight_dependency
        )
        if total != 100:
            raise ValidationError(f"Risk weights must add up to 100, not {total}.")
        if not 0 <= self.low_max < self.medium_max <= 100:
            raise ValidationError("Thresholds must satisfy 0 <= low_max < medium_max <= 100.")

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def weights_dict(self):
        return {
            "overdue": self.weight_overdue,
            "blocked": self.weight_blocked,
            "workload": self.weight_workload,
            "sprint": self.weight_sprint,
            "dependency": self.weight_dependency,
        }

    def __str__(self):  # pragma: no cover - admin display
        return f"Risk config for {self.organization.name}"


class RiskAssessment(models.Model):
    CATEGORY_LOW = "low"
    CATEGORY_MEDIUM = "medium"
    CATEGORY_HIGH = "high"
    CATEGORY_CHOICES = [
        (CATEGORY_LOW, "Low Risk"),
        (CATEGORY_MEDIUM, "Medium Risk"),
        (CATEGORY_HIGH, "High Risk"),
    ]

    project = models.ForeignKey(
        "projects.Project", on_delete=models.CASCADE, related_name="risk_assessments"
    )
    score = models.PositiveIntegerField(help_text="0–100, from the rule-based formula.")
    category = models.CharField(max_length=10, choices=CATEGORY_CHOICES)
    computed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="risk_assessments_computed",
    )
    # Everything the score was built from: weights, thresholds, each
    # factor's ratio and raw numbers, problems and actions. History
    # stays readable even if the config changes later.
    snapshot_json = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["project", "-created_at"])]

    @property
    def computed_at(self):
        return self.created_at

    @property
    def problems(self):
        return self.snapshot_json.get("problems", [])

    @property
    def recommended_actions(self):
        return self.snapshot_json.get("recommended_actions", [])

    def __str__(self):  # pragma: no cover - admin display
        return f"{self.project.name}: {self.score}/100 ({self.category})"


class RiskFactor(models.Model):
    """One row of the explanation: how much this factor added, and why."""

    assessment = models.ForeignKey(
        RiskAssessment, on_delete=models.CASCADE, related_name="factors"
    )
    factor_key = models.CharField(max_length=20)  # overdue / blocked / ...
    factor_name = models.CharField(max_length=100)
    # The raw numbers behind the ratio, in plain words.
    value = models.CharField(max_length=200)
    ratio = models.FloatField(help_text="Component normalised to 0–1.")
    contribution_points = models.FloatField(help_text="Weight x ratio, out of 100.")
    explanation = models.TextField()

    class Meta:
        ordering = ["-contribution_points"]

    def __str__(self):  # pragma: no cover - admin display
        return f"{self.factor_name}: +{self.contribution_points}"


class WorkloadRecommendation(models.Model):
    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_REJECTED, "Rejected"),
    ]

    project = models.ForeignKey(
        "projects.Project", on_delete=models.CASCADE, related_name="workload_recommendations"
    )
    # The existing task to assign, or None for a not-yet-created task
    # (the manager typed the new task's details into the form instead).
    task = models.ForeignKey(
        "tasks.Task", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="workload_recommendations",
    )
    recommended_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="workload_recommendations",
    )
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=STATUS_PENDING)
    # The full reasoning: suitability score and its four components,
    # workload numbers, matched skills, estimated hours. Stored so a
    # reviewer can audit the recommendation after the fact.
    reason_json = models.JSONField(default=dict, blank=True)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="workload_recommendations_requested",
    )
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="workload_recommendations_decided",
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):  # pragma: no cover - admin display
        return f"Recommend {self.recommended_user.username} for {self.task or 'new task'} ({self.status})"

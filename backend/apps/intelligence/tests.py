"""
Risk + workload tests (Phase 4 scope).

Risk scores here are HAND-COMPUTED from the formula in
IMPLEMENTATION_PLAN.md §6.3 / docs/risk-engine.md — if the engine
ever disagrees with these numbers, the engine is wrong, not the test.
"""
from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase

from apps.common.test_helpers import (
    add_project_member,
    auth_client,
    create_project,
    make_org_team,
)
from apps.tasks.models import Task, TaskDependency

from .models import RiskAssessment
from .risk import compute_score


def _task(project, title, status, assignee, est, due, reporter):
    return Task.objects.create(
        project=project, title=title, status=status, assignee=assignee,
        estimated_hours=Decimal(str(est)), due_date=due, reporter=reporter,
    )


class RiskScoringTests(TestCase):
    def test_plan_worked_example_scores_38(self):
        """Plan §6.4: 0.30/0.20/0.60/0.50/0.40 -> 37.5 -> 38, Medium."""
        components = {
            "overdue": 0.30, "blocked": 0.20, "workload": 0.60,
            "sprint": 0.50, "dependency": 0.40,
        }
        weights = {"overdue": 30, "blocked": 25, "workload": 20, "sprint": 15, "dependency": 10}
        self.assertEqual(compute_score(components, weights), 38)

    def test_compute_score_bounds(self):
        weights = {"overdue": 30, "blocked": 25, "workload": 20, "sprint": 15, "dependency": 10}
        self.assertEqual(compute_score({}, weights), 0)
        self.assertEqual(
            compute_score({k: 1.0 for k in weights}, weights), 100
        )

    def test_empty_project_scores_zero(self):
        org, admin, manager, developer = make_org_team()
        project = create_project(org, manager, name="Empty")
        client = auth_client(manager)
        response = client.post(f"/api/v1/projects/{project.id}/risk/analyze/")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["score"], 0)
        self.assertEqual(response.data["category"], "low")
        # The explanation says why: nothing to measure yet.
        self.assertTrue(any("No tasks" in p for p in response.data["problems"]))
        factors = {f["factor_key"]: f for f in response.data["factors"]}
        self.assertEqual(len(factors), 5)
        self.assertEqual(factors["overdue"]["contribution_points"], 0)

    def test_fixed_dataset_hand_computed_score_27(self):
        """10 open tasks: 3 overdue, 2 blocked; utils 0.5 vs 0.1;
        2 dependencies, 1 delayed. Expected:
        30*0.3 + 25*0.2 + 20*0.4 + 15*0 + 10*0.5 = 9+5+8+0+5 = 27, Low."""
        org, admin, manager, developer = make_org_team()
        project = create_project(org, manager)
        add_project_member(project, developer, "developer")
        # Second developer, so workload spread can be measured.
        from apps.common.test_helpers import add_org_member, create_user

        dev2 = create_user("developer2")
        add_org_member(org, dev2, "developer")
        add_project_member(project, dev2, "developer")

        yesterday = date.today() - timedelta(days=1)
        next_week = date.today() + timedelta(days=7)
        # Developer (dev1): 3 overdue tasks, 20h total.
        overdue = [
            _task(project, f"Overdue {i}", "todo", developer, est, yesterday, manager)
            for i, est in enumerate([8, 6, 6])
        ]
        # Developer2: 2 blocked tasks, 4h total.
        _task(project, "Blocked A", "blocked", dev2, 2, next_week, manager)
        _task(project, "Blocked B", "blocked", dev2, 2, next_week, manager)
        # 5 unassigned tasks, no estimate, due next week.
        plain = [
            _task(project, f"Plain {i}", "todo", None, 0, next_week, manager)
            for i in range(5)
        ]
        # Dependencies: one delayed (points at an overdue task), one fine.
        TaskDependency.objects.create(task=plain[0], depends_on_task=overdue[0])
        TaskDependency.objects.create(task=plain[1], depends_on_task=plain[2])

        client = auth_client(manager)
        response = client.post(f"/api/v1/projects/{project.id}/risk/analyze/")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["score"], 27)
        self.assertEqual(response.data["category"], "low")
        factors = {f["factor_key"]: f for f in response.data["factors"]}
        self.assertEqual(factors["overdue"]["contribution_points"], 9.0)
        self.assertEqual(factors["blocked"]["contribution_points"], 5.0)
        self.assertEqual(factors["workload"]["contribution_points"], 8.0)
        self.assertEqual(factors["sprint"]["contribution_points"], 0)
        self.assertEqual(factors["dependency"]["contribution_points"], 5.0)
        self.assertIn("3 of 10 open tasks overdue", factors["overdue"]["value"])
        # Problems mention the real issues, actions follow from them.
        self.assertTrue(any("overdue" in p.lower() for p in response.data["problems"]))
        self.assertTrue(response.data["recommended_actions"])

    def test_risk_latest_and_history(self):
        org, admin, manager, developer = make_org_team()
        project = create_project(org, manager)
        client = auth_client(manager)
        # No analysis yet: latest says so honestly, it does not invent one.
        self.assertIsNone(
            client.get(f"/api/v1/projects/{project.id}/risk/latest/").data["assessment"]
        )
        client.post(f"/api/v1/projects/{project.id}/risk/analyze/")
        client.post(f"/api/v1/projects/{project.id}/risk/analyze/")
        latest = client.get(f"/api/v1/projects/{project.id}/risk/latest/")
        self.assertEqual(latest.status_code, 200)
        self.assertEqual(latest.data["score"], 0)
        history = client.get(f"/api/v1/projects/{project.id}/risk/history/")
        self.assertEqual(history.data["count"], 2)

    def test_weight_change_affects_future_only(self):
        """Overdue weight 100, rest 0: score = overdue ratio x 100.
        The earlier assessment keeps the OLD weights in its snapshot."""
        org, admin, manager, developer = make_org_team()
        project = create_project(org, manager)
        add_project_member(project, developer, "developer")
        yesterday = date.today() - timedelta(days=1)
        _task(project, "Late", "todo", developer, 2, yesterday, manager)
        _task(project, "On time", "todo", developer, 2, date.today() + timedelta(days=7), manager)
        client = auth_client(manager)
        first = client.post(f"/api/v1/projects/{project.id}/risk/analyze/")
        # 1 of 2 overdue -> 30*0.5 = 15 with default weights.
        self.assertEqual(first.data["score"], 15)
        # Change the weights (manager may; weights must still sum to 100).
        config = client.patch(f"/api/v1/organizations/{org.id}/risk-configuration/", {
            "weight_overdue": 100, "weight_blocked": 0, "weight_workload": 0,
            "weight_sprint": 0, "weight_dependency": 0,
        })
        self.assertEqual(config.status_code, 200)
        second = client.post(f"/api/v1/projects/{project.id}/risk/analyze/")
        self.assertEqual(second.data["score"], 50)  # 100 x 0.5
        # History is NOT rewritten: the first assessment still says 15.
        history = client.get(f"/api/v1/projects/{project.id}/risk/history/")
        scores = sorted(a["score"] for a in history.data["results"])
        self.assertEqual(scores, [15, 50])
        first_snapshot = next(
            a for a in history.data["results"] if a["score"] == 15
        )
        self.assertEqual(first_snapshot["snapshot_json"]["weights"]["overdue"], 30)

    def test_weight_sum_must_be_100(self):
        org, admin, manager, developer = make_org_team()
        client = auth_client(manager)
        response = client.patch(f"/api/v1/organizations/{org.id}/risk-configuration/", {
            "weight_overdue": 50, "weight_blocked": 50, "weight_workload": 50,
            "weight_sprint": 0, "weight_dependency": 0,
        })
        self.assertEqual(response.status_code, 400)

    def test_developer_cannot_change_risk_weights(self):
        org, admin, manager, developer = make_org_team()
        client = auth_client(developer)
        response = client.patch(f"/api/v1/organizations/{org.id}/risk-configuration/", {
            "weight_overdue": 100, "weight_blocked": 0, "weight_workload": 0,
            "weight_sprint": 0, "weight_dependency": 0,
        })
        self.assertEqual(response.status_code, 403)


class WorkloadTests(TestCase):
    def setUp(self):
        self.org, self.admin, self.manager, self.developer = make_org_team()
        self.project = create_project(self.org, self.manager)
        add_project_member(self.project, self.developer, "developer")
        from apps.common.test_helpers import add_org_member, create_user

        self.dev2 = create_user("developer2")
        add_org_member(self.org, self.dev2, "developer")
        add_project_member(self.project, self.dev2, "developer")
        # dev1 (developer): python, almost full (36h of 40h used).
        self.developer.profile.skills = ["python"]
        self.developer.profile.save()
        # dev2: react, completely free.
        self.dev2.profile.skills = ["react"]
        self.dev2.profile.save()
        next_week = date.today() + timedelta(days=7)
        _task(self.project, "Big python job", "in_progress", self.developer, 36, next_week, self.manager)
        self.task = _task(
            self.project, "Build react dashboard", "todo", None, 8, next_week, self.manager
        )

    def test_capacity_overflow_is_never_recommended(self):
        """dev1 has 4h free but the task needs 8h: dev1 must be
        excluded, not just ranked last."""
        client = auth_client(self.manager)
        response = client.post(f"/api/v1/projects/{self.project.id}/workload/recommend/", {
            "task_id": self.task.id,
        })
        self.assertEqual(response.status_code, 201)
        usernames = [r["recommended_username"] for r in response.data["recommendations"]]
        self.assertEqual(usernames, ["developer2"])
        self.assertEqual(len(response.data["excluded"]), 1)
        self.assertEqual(response.data["excluded"][0]["username"], "developer")
        rec = response.data["recommendations"][0]
        self.assertEqual(rec["status"], "pending")
        # The recommendation explains itself.
        self.assertIn("react", rec["reason_json"]["matched_skills"])
        self.assertGreater(rec["reason_json"]["suitability"], 0)

    def test_approve_creates_the_assignment(self):
        client = auth_client(self.manager)
        rec_id = client.post(
            f"/api/v1/projects/{self.project.id}/workload/recommend/",
            {"task_id": self.task.id},
        ).data["recommendations"][0]["id"]
        # Before approval the task is still unassigned.
        self.assertIsNone(Task.objects.get(pk=self.task.id).assignee)
        approved = client.post(f"/api/v1/workload-recommendations/{rec_id}/approve/")
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.data["status"], "approved")
        self.assertIsNotNone(approved.data["decided_by"])
        self.assertEqual(Task.objects.get(pk=self.task.id).assignee, self.dev2)
        # Approving twice is rejected.
        self.assertEqual(
            client.post(f"/api/v1/workload-recommendations/{rec_id}/approve/").status_code,
            400,
        )

    def test_rejection_is_stored_and_assigns_nothing(self):
        client = auth_client(self.manager)
        rec_id = client.post(
            f"/api/v1/projects/{self.project.id}/workload/recommend/",
            {"task_id": self.task.id},
        ).data["recommendations"][0]["id"]
        rejected = client.post(
            f"/api/v1/workload-recommendations/{rec_id}/reject/",
            {"reason": "dev2 is on leave next week"},
        )
        self.assertEqual(rejected.status_code, 200)
        self.assertEqual(rejected.data["status"], "rejected")
        self.assertEqual(
            rejected.data["reason_json"]["rejection_reason"], "dev2 is on leave next week"
        )
        self.assertIsNone(Task.objects.get(pk=self.task.id).assignee)

    def test_developer_cannot_request_recommendations(self):
        client = auth_client(self.developer)
        response = client.post(f"/api/v1/projects/{self.project.id}/workload/recommend/", {
            "task_id": self.task.id,
        })
        self.assertEqual(response.status_code, 403)

    def test_workload_summary_is_real_numbers(self):
        client = auth_client(self.manager)
        response = client.get(f"/api/v1/projects/{self.project.id}/workload/")
        self.assertEqual(response.status_code, 200)
        by_name = {r["username"]: r for r in response.data["results"]}
        self.assertEqual(by_name["developer"]["assigned_hours"], 36.0)
        self.assertEqual(by_name["developer"]["available_hours"], 4.0)
        self.assertEqual(by_name["developer2"]["assigned_hours"], 0.0)
        self.assertEqual(by_name["developer2"]["available_hours"], 40.0)

    def test_new_task_recommendation_without_task_id(self):
        """A not-yet-created task: title + estimate + skills in the body."""
        client = auth_client(self.manager)
        response = client.post(f"/api/v1/projects/{self.project.id}/workload/recommend/", {
            "title": "Fix react bug", "estimated_hours": 4,
            "required_skills": ["react"],
        })
        self.assertEqual(response.status_code, 201)
        self.assertIsNone(response.data["task"])
        self.assertEqual(
            response.data["recommendations"][0]["recommended_username"], "developer2"
        )

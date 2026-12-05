"""Shared helpers for DevSync backend tests.

These helpers build the standard fixtures: users, an organisation
with an admin / manager / developer, and a project. Tests in every
app import from here so the setup stays identical everywhere.
"""
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.accounts.models import Organization, OrganizationMembership
from apps.projects.models import Project, ProjectMember

User = get_user_model()

PASSWORD = "StrongPass123!"


def create_user(username, password=PASSWORD, email=None, **kwargs):
    return User.objects.create_user(
        username=username,
        email=email or f"{username}@example.com",
        password=password,
        **kwargs,
    )


def create_org(name="Acme"):
    """Create an organisation (no members yet)."""
    return Organization.objects.create(name=name)


def add_org_member(org, user, role="developer"):
    return OrganizationMembership.objects.create(organization=org, user=user, role=role)


def make_org_team():
    """Return (org, admin, manager, developer) with memberships set."""
    org = create_org()
    admin = create_user("admin")
    manager = create_user("manager")
    developer = create_user("developer")
    add_org_member(org, admin, "admin")
    add_org_member(org, manager, "manager")
    add_org_member(org, developer, "developer")
    return org, admin, manager, developer


def create_project(org, creator, name="Website Redesign"):
    """Create a project and make `creator` its manager member."""
    project = Project.objects.create(
        organization=org, name=name, status="active", created_by=creator
    )
    ProjectMember.objects.create(project=project, user=creator, role="manager")
    return project


def add_project_member(project, user, role="developer"):
    return ProjectMember.objects.create(project=project, user=user, role=role)


def auth_client(user):
    """An APIClient authenticated as `user` (JWT not needed for
    permission tests — force_authenticate is the standard shortcut)."""
    client = APIClient()
    client.force_authenticate(user=user)
    return client

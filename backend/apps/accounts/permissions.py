"""
Role helpers — the single source of truth for permissions.

Every view asks these questions, never the frontend:
  * What is this user's role in this organisation?
  * What is this user's role on this project?

Rules (from IMPLEMENTATION_PLAN.md §3):
  * Organisation admins can do everything inside their organisation,
    including managing a project even without a ProjectMember row.
  * A project manager can create projects, invite members and assign
    tasks — but only inside organisations where they hold that role.
  * A developer can only see projects they are a member of, and can
    only change tasks assigned to them (or, for comments/time, tasks
    on projects they belong to).
"""
from django.apps import apps


def get_org_role(user, organization):
    """Return 'admin' / 'manager' / 'developer', or None if not a member."""
    if not user or not user.is_authenticated:
        return None
    membership = user.organization_memberships.filter(organization=organization).first()
    return membership.role if membership else None


def is_org_admin(user, organization):
    return get_org_role(user, organization) == "admin"


def get_project_role(user, project):
    """Role on a project: 'manager' / 'developer', or None.

    Organisation admins count as managers on every project in their
    organisation, even without a ProjectMember row.
    """
    if not user or not user.is_authenticated:
        return None
    if is_org_admin(user, project.organization):
        return "manager"
    ProjectMember = apps.get_model("projects", "ProjectMember")
    membership = ProjectMember.objects.filter(project=project, user=user).first()
    return membership.role if membership else None


def is_project_manager(user, project):
    """True for project managers and organisation admins."""
    return get_project_role(user, project) == "manager"


def is_project_member(user, project):
    return get_project_role(user, project) is not None


def can_create_project(user, organization):
    """Only org admins and org managers may create projects."""
    return get_org_role(user, organization) in ("admin", "manager")


def can_manage_project(user, project):
    """Create/edit tasks, milestones, members, sprints."""
    return is_project_manager(user, project)


def can_view_project(user, project):
    return is_project_member(user, project)

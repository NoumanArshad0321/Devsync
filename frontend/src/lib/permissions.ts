// Phase 3 — permission helpers (pure functions, so they are unit-tested).
//
// IMPORTANT: these only decide what the UI *shows*. The real security is
// the backend (Phase 2): a Developer calling POST /projects/ gets a 403
// even if they somehow render the button. Hiding a button is presentation,
// never protection — see IMPLEMENTATION_PLAN.md §3.
import type { OrganizationMember, OrgRole, ProjectMember } from "./types";

// A user can create a project when they are an admin or a manager in ANY
// organisation they belong to. Developers cannot.
export function canCreateProject(memberships: OrganizationMember[]): boolean {
  return memberships.some((m) => m.role === "admin" || m.role === "manager");
}

// The current user's role inside one organisation (null = not a member).
export function orgRoleFor(
  memberships: OrganizationMember[],
  userId: number,
): OrgRole | null {
  return memberships.find((m) => m.user === userId)?.role ?? null;
}

// The current user's role inside one project (null = not a member).
// Only a project manager may edit the project, add members, or create
// tasks; developers may update the status of their own tasks.
export function projectRoleFor(
  members: ProjectMember[],
  userId: number,
): ProjectMember["role"] | null {
  return members.find((m) => m.user === userId)?.role ?? null;
}

export function canManageProject(
  members: ProjectMember[],
  userId: number,
): boolean {
  return projectRoleFor(members, userId) === "manager";
}

// Phase 3 — tests for the permission helpers (lib/permissions.ts).
// These decide what the UI shows. Remember: hiding a button is only
// presentation — the backend still enforces the same rules (Phase 2 tests
// prove a developer POST /projects/ gets a 403).
import { describe, expect, it } from "vitest";
import { canCreateProject, canManageProject, projectRoleFor } from "@/lib/permissions";
import type { OrganizationMember, ProjectMember } from "@/lib/types";

function orgMember(user: number, role: OrganizationMember["role"]): OrganizationMember {
  return { id: user, organization: 1, user, username: `user${user}`, email: "", role, joined_at: "" };
}

function projectMember(user: number, role: ProjectMember["role"]): ProjectMember {
  return { id: user, project: 1, user, username: `user${user}`, email: "", role, joined_at: "" };
}

describe("canCreateProject", () => {
  it("allows admins and managers, but not developers", () => {
    expect(canCreateProject([orgMember(1, "admin")])).toBe(true);
    expect(canCreateProject([orgMember(1, "manager")])).toBe(true);
    expect(canCreateProject([orgMember(1, "developer")])).toBe(false);
  });

  it("is true when the user manages any one of several organisations", () => {
    const memberships = [orgMember(1, "developer"), { ...orgMember(1, "manager"), organization: 2 }];
    expect(canCreateProject(memberships)).toBe(true);
  });

  it("is false with no memberships at all", () => {
    expect(canCreateProject([])).toBe(false);
  });
});

describe("projectRoleFor / canManageProject", () => {
  it("returns the user's role in the project, or null when not a member", () => {
    const members = [projectMember(1, "manager"), projectMember(2, "developer")];
    expect(projectRoleFor(members, 1)).toBe("manager");
    expect(projectRoleFor(members, 2)).toBe("developer");
    expect(projectRoleFor(members, 99)).toBeNull();
  });

  it("only a project manager can manage the project", () => {
    const members = [projectMember(1, "manager"), projectMember(2, "developer")];
    expect(canManageProject(members, 1)).toBe(true);
    expect(canManageProject(members, 2)).toBe(false);
  });
});

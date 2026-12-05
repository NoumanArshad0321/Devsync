// Phase 3 — permission test for the Projects page.
// A developer must NOT see the "New project" action; a manager must.
// The auth context and the API services are mocked here, so this tests
// the page's own role logic — the backend's 403 enforcement is covered
// separately by the Phase 2 backend tests.
import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ProjectsPage from "@/app/projects/page";

vi.mock("next/navigation", () => ({
  usePathname: () => "/projects",
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
}));

const mockUseAuth = vi.fn();
vi.mock("@/lib/auth", () => ({
  useAuth: () => mockUseAuth(),
}));

vi.mock("@/lib/services", () => ({
  organizationsApi: {
    list: vi.fn(),
    members: vi.fn(),
  },
  projectsApi: {
    list: vi.fn(),
    create: vi.fn(),
  },
  // Phase 5 — AppShell shows an unread-notification badge, so the
  // services mock must provide this export too.
  notificationsApi: {
    unreadCount: vi.fn().mockResolvedValue(0),
  },
}));

import { organizationsApi, projectsApi } from "@/lib/services";

const mockedProjectsApi = vi.mocked(projectsApi);
const mockedOrgsApi = vi.mocked(organizationsApi);

function mockUser(role: "developer" | "manager") {
  mockUseAuth.mockReturnValue({
    user: { id: 7, username: "dev1", email: "dev1@example.com", first_name: "", last_name: "", date_joined: "" },
    loading: false,
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
    refreshUser: vi.fn(),
  });
  mockedProjectsApi.list.mockResolvedValue([]);
  mockedOrgsApi.list.mockResolvedValue([
    { id: 1, name: "DevSync Demo", slug: "devsync-demo", created_by: 1, member_count: 4, created_at: "", updated_at: "" },
  ]);
  mockedOrgsApi.members.mockResolvedValue([
    { id: 1, organization: 1, user: 7, username: "dev1", email: "dev1@example.com", role, joined_at: "" },
  ]);
}

describe("Projects page — create-project permission", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("hides the New project button from a developer", async () => {
    mockUser("developer");
    render(<ProjectsPage />);
    await waitFor(() => expect(screen.getByText("No projects yet")).toBeInTheDocument());
    expect(screen.queryByRole("button", { name: "New project" })).not.toBeInTheDocument();
  });

  it("shows the New project button to a manager", async () => {
    mockUser("manager");
    render(<ProjectsPage />);
    await waitFor(() => expect(screen.getByText("No projects yet")).toBeInTheDocument());
    expect(screen.getByRole("button", { name: "New project" })).toBeInTheDocument();
  });
});

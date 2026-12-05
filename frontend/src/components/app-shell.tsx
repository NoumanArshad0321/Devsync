// Phase 3 — the logged-in app shell + auth guard.
// Every page under (app)/ uses this layout: a sidebar (Dashboard,
// Projects) and a top bar with the signed-in user and a Log out button.
// `requireAuth` redirects visitors without a session to /login; it does
// not render protected content for a moment while the session loads —
// that would flash private data to a logged-out visitor.
"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { Bell, FolderKanban, LayoutDashboard, LogOut } from "lucide-react";
import { useAuth } from "@/lib/auth";
import { notificationsApi } from "@/lib/services";
import { cn } from "@/lib/utils";
import { LoadingState } from "@/components/ui/card";

const NAV = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/projects", label: "Projects", icon: FolderKanban },
  { href: "/notifications", label: "Notifications", icon: Bell },
];

export function AppShell({ children }: { children: ReactNode }) {
  const { user, loading, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  // Phase 5 — unread notification count for the sidebar badge.
  // Best-effort: if the call fails the badge just stays hidden.
  const [unread, setUnread] = useState(0);

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [loading, user, router]);

  useEffect(() => {
    if (user) {
      notificationsApi.unreadCount().then(setUnread).catch(() => undefined);
    }
  }, [user]);

  if (loading || !user) {
    return (
      <div className="mx-auto max-w-5xl px-4 py-10">
        <LoadingState label="Checking your session…" />
      </div>
    );
  }

  return (
    <div className="flex min-h-screen">
      <aside className="flex w-56 shrink-0 flex-col border-r border-zinc-200 bg-zinc-50">
        <Link href="/dashboard" className="flex items-center gap-2 px-5 py-4">
          <span className="flex h-8 w-8 items-center justify-center rounded-md bg-zinc-900 text-sm font-bold text-white">
            D
          </span>
          <span className="text-base font-semibold">DevSync</span>
        </Link>
        <nav className="flex flex-col gap-1 px-3">
          {NAV.map(({ href, label, icon: Icon }) => {
            const active = pathname === href || pathname.startsWith(`${href}/`);
            return (
              <Link
                key={href}
                href={href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex items-center gap-2 rounded-md px-3 py-2 text-sm font-medium",
                  active ? "bg-zinc-200 text-zinc-900" : "text-zinc-600 hover:bg-zinc-100",
                )}
              >
                <Icon className="h-4 w-4" aria-hidden />
                {label}
                {href === "/notifications" && unread > 0 && (
                  <span className="ml-auto rounded-full bg-amber-500 px-2 py-0.5 text-xs font-semibold text-white">
                    {unread}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>
        <div className="mt-auto border-t border-zinc-200 p-4">
          <p className="truncate text-sm font-medium">{user.username}</p>
          <p className="truncate text-xs text-zinc-500">{user.email}</p>
          <button
            type="button"
            onClick={() => void logout().then(() => router.replace("/login"))}
            className="mt-3 flex items-center gap-2 rounded-md px-2 py-1.5 text-sm text-zinc-600 hover:bg-zinc-100"
          >
            <LogOut className="h-4 w-4" aria-hidden />
            Log out
          </button>
        </div>
      </aside>
      <main className="min-w-0 flex-1 px-6 py-6 sm:px-8">{children}</main>
    </div>
  );
}

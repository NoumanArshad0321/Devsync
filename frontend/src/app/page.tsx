// Phase 3 — landing page (public).
// The first thing a visitor sees: what DevSync is, what makes it different
// (explainable risk, manager-approved workload help, requirement tracing),
// and links to log in or register. Logged-in users are sent straight to
// the dashboard — they should never land here by accident.
"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { ArrowRight, GitBranch, KanbanSquare, ShieldCheck, TrendingUp } from "lucide-react";
import { useAuth } from "@/lib/auth";
import { Button } from "@/components/ui/button";

const FEATURES = [
  {
    icon: KanbanSquare,
    title: "Kanban that stays saved",
    body: "Drag a task to another column and it is stored in the database — refresh the page and it is still there.",
  },
  {
    icon: TrendingUp,
    title: "Risk you can explain",
    body: "Every risk score shows the overdue, blocked and overloaded work behind it. No black-box numbers. (Phase 4)",
  },
  {
    icon: ShieldCheck,
    title: "Recommendations, not orders",
    body: "Workload suggestions are approved by a manager first. DevSync never reassigns work by itself. (Phase 4)",
  },
  {
    icon: GitBranch,
    title: "GitHub, linked to tasks",
    body: "Pull requests and issues connect to the tasks they belong to, so activity is real, not typed in. (Phase 5)",
  },
];

export default function LandingPage() {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading && user) router.replace("/dashboard");
  }, [loading, user, router]);

  return (
    <div className="min-h-screen">
      <header className="mx-auto flex max-w-5xl items-center justify-between px-6 py-5">
        <span className="flex items-center gap-2">
          <span className="flex h-8 w-8 items-center justify-center rounded-md bg-zinc-900 text-sm font-bold text-white">
            D
          </span>
          <span className="text-base font-semibold">DevSync</span>
        </span>
        <div className="flex items-center gap-2">
          <Link href="/login">
            <Button variant="ghost">Log in</Button>
          </Link>
          <Link href="/register">
            <Button>Create account</Button>
          </Link>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-6 py-16 text-center sm:py-24">
        <p className="text-sm font-medium text-zinc-500">DevSync 2.0</p>
        <h1 className="mx-auto mt-4 max-w-2xl text-4xl font-bold leading-tight tracking-tight sm:text-5xl">
          Project management that understands your project
        </h1>
        <p className="mx-auto mt-4 max-w-xl text-lg text-zinc-600">
          Plan projects, track tasks on a Kanban board, and see — with reasons —
          where the risk is and who is overloaded.
        </p>
        <div className="mt-8 flex items-center justify-center gap-3">
          <Link href="/register">
            <Button size="lg">
              Get started <ArrowRight className="h-4 w-4" aria-hidden />
            </Button>
          </Link>
          <Link href="/login">
            <Button size="lg" variant="outline">
              Log in
            </Button>
          </Link>
        </div>

        <div className="mt-20 grid gap-4 text-left sm:grid-cols-2">
          {FEATURES.map(({ icon: Icon, title, body }) => (
            <div key={title} className="rounded-lg border border-zinc-200 p-5">
              <Icon className="h-5 w-5 text-zinc-900" aria-hidden />
              <h2 className="mt-3 text-base font-semibold">{title}</h2>
              <p className="mt-1 text-sm text-zinc-600">{body}</p>
            </div>
          ))}
        </div>
        <p className="mt-12 text-xs text-zinc-400">
          Built for small software teams and university software-engineering projects.
        </p>
      </main>
    </div>
  );
}

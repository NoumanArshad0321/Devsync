// Phase 3 — login page.
// React Hook Form + Zod validate the form before anything is sent
// (username required, password required). On submit it calls the auth
// context login() (POST /auth/login/); a wrong password shows the
// backend's error message, not a generic one. Demo accounts are listed
// on the page so the FYP demo can be signed into in one click.
"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { useAuth } from "@/lib/auth";
import { apiErrorMessage } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { FieldError, Input, Label } from "@/components/ui/form";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

const loginSchema = z.object({
  username: z.string().min(1, "Username is required."),
  password: z.string().min(1, "Password is required."),
});

type LoginForm = z.infer<typeof loginSchema>;

// Demo accounts from the Phase 2 seed (backend: python manage.py seed_demo).
// Password is the same for all four: DemoPass123!
const DEMO_ACCOUNTS = [
  { username: "manager", label: "Project Manager" },
  { username: "dev1", label: "Developer 1" },
  { username: "dev2", label: "Developer 2" },
  { username: "admin", label: "Admin" },
];

export default function LoginPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [quickLogin, setQuickLogin] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors, isSubmitting },
  } = useForm<LoginForm>({ resolver: zodResolver(loginSchema) });

  async function onSubmit(data: LoginForm) {
    setError(null);
    try {
      await login(data.username, data.password);
      router.replace("/dashboard");
    } catch (err) {
      setError(apiErrorMessage(err, "Login failed. Check your username and password."));
    }
  }

  // One-click demo login: fills the form and submits it, so the examiner
  // can sign in as a manager or a developer without typing credentials.
  async function loginAs(username: string) {
    setValue("username", username);
    setValue("password", "DemoPass123!");
    setQuickLogin(username);
    setError(null);
    try {
      await login(username, "DemoPass123!");
      router.replace("/dashboard");
    } catch (err) {
      setError(apiErrorMessage(err, "Demo login failed. Is the backend running with seed data?"));
      setQuickLogin(null);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center px-4">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle>Log in to DevSync</CardTitle>
          <CardDescription>Use your DevSync account to continue.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-4">
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="username">Username</Label>
              <Input id="username" autoComplete="username" {...register("username")} />
              <FieldError message={errors.username?.message} />
            </div>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="password">Password</Label>
              <Input
                id="password"
                type="password"
                autoComplete="current-password"
                {...register("password")}
              />
              <FieldError message={errors.password?.message} />
            </div>
            {error ? (
              <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
                {error}
              </p>
            ) : null}
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? "Logging in…" : "Log in"}
            </Button>
          </form>

          <div className="mt-6 border-t border-zinc-200 pt-4">
            <p className="text-xs font-medium text-zinc-500">
              Demo accounts (password: DemoPass123!)
            </p>
            <div className="mt-2 flex flex-wrap gap-2">
              {DEMO_ACCOUNTS.map(({ username, label }) => (
                <Button
                  key={username}
                  variant="outline"
                  size="sm"
                  disabled={quickLogin !== null}
                  onClick={() => void loginAs(username)}
                >
                  {quickLogin === username ? "Signing in…" : label}
                </Button>
              ))}
            </div>
          </div>

          <p className="mt-6 text-center text-sm text-zinc-500">
            No account yet?{" "}
            <Link href="/register" className="font-medium text-zinc-900 underline">
              Create one
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}

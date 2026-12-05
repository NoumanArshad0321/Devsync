// Phase 3 — small shared helpers.
// `cn` merges Tailwind classes (shadcn/ui convention): later classes win,
// so a component's default styling can be overridden by the caller.
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

// Format an ISO date string for display, e.g. "2026-12-05" -> "5 Dec 2026".
// Returns an em dash when there is no date, so empty dates are honest.
export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

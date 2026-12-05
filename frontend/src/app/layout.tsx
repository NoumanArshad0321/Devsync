// Phase 3 — root layout.
// Wraps every page in AuthProvider (see lib/auth.tsx) so login state is
// shared app-wide. Metadata describes the product for the browser tab.
import type { Metadata } from "next";
import "./globals.css";
import { AuthProvider } from "@/lib/auth";

export const metadata: Metadata = {
  title: "DevSync 2.0 — Intelligent Project Management",
  description:
    "DevSync 2.0 helps software teams manage projects, track tasks, and understand project risk — with explainable, data-driven recommendations.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}

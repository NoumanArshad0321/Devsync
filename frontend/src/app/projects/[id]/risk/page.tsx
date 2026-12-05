// Phase 4 — risk analysis dashboard.
// The score is computed by the backend (rule-based, docs/risk-engine.md)
// and only displayed here: score, category, one row per factor with its
// raw numbers and contribution, the detected problems, the recommended
// actions, and the history of past assessments. Nothing is invented:
// with no assessment yet the page says so and offers to run one.
"use client";

import { use, useEffect, useState } from "react";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardContent, CardHeader, CardTitle, EmptyState, ErrorState, LoadingState } from "@/components/ui/card";
import { apiErrorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { factorSharePercent, riskCategoryLabel } from "@/lib/intelligence";
import { riskApi } from "@/lib/services";
import { formatDate } from "@/lib/utils";
import type { RiskAssessment } from "@/lib/types";

function categoryColor(category: string): "green" | "amber" | "red" | "zinc" {
  return category === "low" ? "green" : category === "medium" ? "amber" : category === "high" ? "red" : "zinc";
}

export default function RiskPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const projectId = Number(id);
  const { user } = useAuth();
  const [latest, setLatest] = useState<RiskAssessment | null>(null);
  const [history, setHistory] = useState<RiskAssessment[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  async function load() {
    setError(null);
    try {
      const [latestData, historyData] = await Promise.all([
        riskApi.latest(projectId),
        riskApi.history(projectId),
      ]);
      // Latest returns either an assessment or {assessment: null}.
      setLatest("assessment" in latestData ? null : (latestData as RiskAssessment));
      setHistory(historyData.results);
      setLoaded(true);
    } catch (err) {
      setError(apiErrorMessage(err, "Could not load risk analysis."));
    }
  }

  useEffect(() => {
    if (user && Number.isFinite(projectId)) void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, projectId]);

  async function onAnalyze() {
    setActionError(null);
    setAnalyzing(true);
    try {
      await riskApi.analyze(projectId);
      await load();
    } catch (err) {
      setActionError(apiErrorMessage(err, "Could not run the risk analysis."));
    } finally {
      setAnalyzing(false);
    }
  }

  return (
    <AppShell>
      {error ? (
        <ErrorState message={error} onRetry={() => void load()} />
      ) : !loaded ? (
        <LoadingState label="Loading risk analysis…" />
      ) : (
        <>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h1 className="text-2xl font-bold">Risk analysis</h1>
              <p className="mt-1 text-sm text-zinc-500">
                Rule-based risk score, computed from this project&apos;s real tasks — never guessed.
              </p>
            </div>
            <Button onClick={() => void onAnalyze()} disabled={analyzing}>
              {analyzing ? "Analysing…" : latest ? "Re-run analysis" : "Run analysis"}
            </Button>
          </div>
          {actionError ? (
            <p role="alert" className="mt-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{actionError}</p>
          ) : null}

          {!latest ? (
            <div className="mt-6">
              <EmptyState
                title="No risk analysis yet"
                description="Run an analysis to score this project from its real tasks, blocked work, workload and dependencies."
              />
            </div>
          ) : (
            <>
              <div className="mt-6 grid gap-4 lg:grid-cols-3">
                <Card>
                  <CardHeader><CardTitle className="text-sm font-medium text-zinc-500">Risk score</CardTitle></CardHeader>
                  <CardContent>
                    <p className="text-5xl font-bold">{latest.score}<span className="text-2xl text-zinc-400">/100</span></p>
                    <p className="mt-2"><Badge color={categoryColor(latest.category)}>{riskCategoryLabel(latest.category)}</Badge></p>
                    <p className="mt-2 text-xs text-zinc-500">
                      Analysed {formatDate(latest.created_at)}
                      {latest.computed_by_username ? ` by ${latest.computed_by_username}` : ""}
                    </p>
                  </CardContent>
                </Card>
                <Card className="lg:col-span-2">
                  <CardHeader><CardTitle>Detected problems</CardTitle></CardHeader>
                  <CardContent>
                    <ul className="flex list-disc flex-col gap-1 pl-5 text-sm">
                      {latest.problems.map((p) => <li key={p}>{p}</li>)}
                    </ul>
                  </CardContent>
                </Card>
              </div>

              <h2 className="mt-8 text-lg font-semibold">Why this score — factor by factor</h2>
              <div className="mt-4 flex flex-col gap-3">
                {latest.factors.map((f) => (
                  <Card key={f.factor_key}>
                    <CardContent className="pt-5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="text-sm font-semibold">{f.factor_name}</p>
                        <p className="text-sm">
                          <span className="font-bold">+{f.contribution_points}</span>
                          <span className="text-zinc-400"> points</span>
                          {latest.score > 0 ? (
                            <span className="text-zinc-400"> ({factorSharePercent(f.contribution_points, latest.score)}% of the score)</span>
                          ) : null}
                        </p>
                      </div>
                      <p className="mt-1 text-sm text-zinc-600">{f.value}</p>
                      <p className="mt-1 text-sm text-zinc-500">{f.explanation}</p>
                      <div className="mt-2 h-2 overflow-hidden rounded-full bg-zinc-100">
                        <div className="h-full bg-zinc-900" style={{ width: `${Math.min(100, f.contribution_points)}%` }} />
                      </div>
                    </CardContent>
                  </Card>
                ))}
              </div>

              <Card className="mt-6">
                <CardHeader><CardTitle>Recommended actions</CardTitle></CardHeader>
                <CardContent>
                  <ul className="flex list-disc flex-col gap-1 pl-5 text-sm">
                    {latest.recommended_actions.map((a) => <li key={a}>{a}</li>)}
                  </ul>
                </CardContent>
              </Card>
            </>
          )}

          <h2 className="mt-8 text-lg font-semibold">History ({history.length})</h2>
          {history.length === 0 ? (
            <p className="mt-2 text-sm text-zinc-500">No past assessments yet.</p>
          ) : (
            <ul className="mt-4 flex flex-col gap-2">
              {history.map((a) => (
                <li key={a.id} className="flex items-center justify-between gap-3 rounded-md border border-zinc-200 px-4 py-3 text-sm">
                  <span>{formatDate(a.created_at)}</span>
                  <span className="flex items-center gap-2">
                    <span className="font-bold">{a.score}/100</span>
                    <Badge color={categoryColor(a.category)}>{riskCategoryLabel(a.category)}</Badge>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </AppShell>
  );
}

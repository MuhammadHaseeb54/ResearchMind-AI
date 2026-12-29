"use client";

import * as React from "react";
import Link from "next/link";
import { Compass, Download, Info, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import type {
  AppSettingsResponse,
  GapAnalysisReport,
  ResearchDocument,
} from "@/lib/types";
import { cn, downloadTextFile } from "@/lib/utils";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorBanner,
  FallbackNotice,
  PageContainer,
  Select,
} from "@/components/ui/primitives";

export default function GapsPage() {
  const [docs, setDocs] = React.useState<ResearchDocument[]>([]);
  const [settings, setSettings] = React.useState<AppSettingsResponse | null>(null);
  const [selectedIds, setSelectedIds] = React.useState<number[]>([]);
  const [modelName, setModelName] = React.useState("Zephyr-7B");
  const [running, setRunning] = React.useState(false);
  const [report, setReport] = React.useState<GapAnalysisReport | null>(null);
  const [error, setError] = React.useState("");

  React.useEffect(() => {
    Promise.all([api.listDocuments(), api.getSettings()])
      .then(([dRes, sRes]) => {
        setDocs(dRes.documents);
        setSettings(sRes);
        setModelName(sRes.active_model);
        setSelectedIds(dRes.documents.slice(0, 3).map((d) => d.id));
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load documents"));
  }, []);

  const toggleDoc = (id: number) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const handleAnalyze = async () => {
    if (selectedIds.length === 0) return;
    setRunning(true);
    setError("");
    try {
      const res = await api.analyzeGaps(selectedIds, modelName);
      setReport(res.report);
      toast.success("Research gap report generated.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gap analysis failed");
    } finally {
      setRunning(false);
    }
  };

  if (docs.length === 0 && !error) {
    return (
      <PageContainer
        title="Research Gap Analyzer"
        description="Identify documented limitations, recurring patterns within your paper collection, and AI-proposed research questions."
      >
        <EmptyState
          icon={<Compass className="h-6 w-6" />}
          title="Upload research papers to analyze gaps"
          description="Select one or more uploaded PDFs to extract page-cited limitations and future-work opportunities."
          action={
            <Link href="/upload">
              <Button>Upload Research Papers</Button>
            </Link>
          }
        />
      </PageContainer>
    );
  }

  return (
    <PageContainer
      title="Research Gap Analyzer"
      description="Strictly separates documented paper limitations with page references, cross-paper collection patterns, and AI-suggested research directions."
    >
      {error ? <ErrorBanner message={error} /> : null}

      <Card>
        <CardContent className="space-y-4 p-5">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <span className="text-sm font-medium">
              Select paper(s) for gap analysis ({selectedIds.length} selected)
            </span>
            <div className="flex items-center gap-2">
              <Select
                value={modelName}
                onChange={(e) => setModelName(e.target.value)}
                className="w-48"
              >
                {(settings?.models || []).map((m) => (
                  <option key={m.display_name} value={m.display_name}>
                    {m.display_name}
                  </option>
                ))}
              </Select>
              <Button onClick={handleAnalyze} loading={running} disabled={selectedIds.length === 0}>
                <Sparkles className="h-4 w-4" />
                Analyze Research Gaps
              </Button>
            </div>
          </div>

          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
            {docs.map((d) => {
              const active = selectedIds.includes(d.id);
              return (
                <button
                  key={d.id}
                  type="button"
                  onClick={() => toggleDoc(d.id)}
                  className={cn(
                    "flex items-start gap-2.5 rounded-lg border p-3 text-left transition-all cursor-pointer",
                    active
                      ? "border-violet-500 bg-violet-500/10"
                      : "border-[var(--border)] bg-[var(--background)]/50 hover:border-violet-500/40"
                  )}
                >
                  <input type="checkbox" checked={active} readOnly className="mt-1 accent-violet-600" />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium">{d.title}</p>
                    <p className="text-xs text-[var(--muted-foreground)]">{d.page_count} pages</p>
                  </div>
                </button>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {report ? (
        <div className="space-y-6">
          <FallbackNotice usedFallback={report.used_fallback} note={report.fallback_note} />

          <div className="flex items-start gap-2.5 rounded-xl border border-cyan-500/30 bg-cyan-500/10 px-4 py-3 text-xs text-cyan-800 dark:text-cyan-200">
            <Info className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{report.scope_disclaimer}</span>
          </div>

          {/* Tier 1: Documented Paper Evidence */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <Badge variant="green">1. Explicitly Documented in Uploaded Papers</Badge>
              <Button
                variant="outline"
                size="sm"
                onClick={() =>
                  downloadTextFile(
                    JSON.stringify(report, null, 2),
                    "research_gap_report.json",
                    "application/json"
                  )
                }
              >
                <Download className="h-3.5 w-3.5" />
                Export JSON
              </Button>
            </div>
            <div className="grid gap-4 lg:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle>Documented Limitations</CardTitle>
                </CardHeader>
                <CardContent className="space-y-2.5">
                  {report.explicit_limitations.length > 0 ? (
                    report.explicit_limitations.map((item, idx) => (
                      <div
                        key={idx}
                        className="rounded-lg border border-[var(--border)] bg-[var(--background)]/60 p-3 text-xs space-y-1.5"
                      >
                        <div className="flex flex-wrap items-center gap-1.5">
                          <Badge variant="cyan">{item.paper_title.slice(0, 38)}</Badge>
                          <Badge variant="purple">p. {item.page_numbers.join(", ")}</Badge>
                        </div>
                        <p className="leading-relaxed text-[var(--muted-foreground)]">
                          {item.statement}
                        </p>
                      </div>
                    ))
                  ) : (
                    <p className="text-xs text-[var(--muted-foreground)]">
                      No explicit limitation statements detected.
                    </p>
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Documented Future-Work Recommendations</CardTitle>
                </CardHeader>
                <CardContent className="space-y-2.5">
                  {report.explicit_future_work.length > 0 ? (
                    report.explicit_future_work.map((item, idx) => (
                      <div
                        key={idx}
                        className="rounded-lg border border-[var(--border)] bg-[var(--background)]/60 p-3 text-xs space-y-1.5"
                      >
                        <div className="flex flex-wrap items-center gap-1.5">
                          <Badge variant="cyan">{item.paper_title.slice(0, 38)}</Badge>
                          <Badge variant="purple">p. {item.page_numbers.join(", ")}</Badge>
                        </div>
                        <p className="leading-relaxed text-[var(--muted-foreground)]">
                          {item.statement}
                        </p>
                      </div>
                    ))
                  ) : (
                    <p className="text-xs text-[var(--muted-foreground)]">
                      No explicit future-work statements detected.
                    </p>
                  )}
                </CardContent>
              </Card>
            </div>
          </div>

          {/* Tier 2: Patterns Across Collection */}
          <div className="space-y-3">
            <Badge variant="cyan">2. Patterns Identified Across Supplied Collection</Badge>
            <div className="grid gap-4 md:grid-cols-3">
              {[
                { title: "Recurring Limitations", items: report.recurring_limitations },
                { title: "Methodological Divergences", items: report.methodological_divergences },
                {
                  title: "Underexplored Areas (Within Collection)",
                  items: report.underexplored_areas_in_collection,
                },
              ].map((col) => (
                <Card key={col.title}>
                  <CardHeader>
                    <CardTitle>{col.title}</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <ul className="list-disc space-y-1.5 pl-4 text-xs leading-relaxed text-[var(--muted-foreground)]">
                      {col.items.map((it, i) => (
                        <li key={i}>{it}</li>
                      ))}
                    </ul>
                  </CardContent>
                </Card>
              ))}
            </div>
          </div>

          {/* Tier 3: AI-Generated Research Opportunities */}
          <div className="space-y-3">
            <Badge variant="purple">
              3. AI-Generated Potential Research Opportunities (Verify Against Broader Literature)
            </Badge>
            <div className="grid gap-4 md:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle>Suggested Research Directions</CardTitle>
                </CardHeader>
                <CardContent>
                  <ul className="list-disc space-y-2 pl-4 text-sm text-[var(--muted-foreground)]">
                    {report.suggested_research_directions.map((d, i) => (
                      <li key={i}>{d}</li>
                    ))}
                  </ul>
                </CardContent>
              </Card>
              <Card>
                <CardHeader>
                  <CardTitle>Potential Research Questions</CardTitle>
                </CardHeader>
                <CardContent>
                  <ul className="list-disc space-y-2 pl-4 text-sm text-[var(--muted-foreground)]">
                    {report.potential_research_questions.map((q, i) => (
                      <li key={i}>{q}</li>
                    ))}
                  </ul>
                </CardContent>
              </Card>
            </div>
          </div>
        </div>
      ) : null}
    </PageContainer>
  );
}

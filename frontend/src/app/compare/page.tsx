"use client";

import * as React from "react";
import Link from "next/link";
import { Download, GitCompareArrows, Sparkles } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { toast } from "sonner";
import { api } from "@/lib/api";
import type {
  AppSettingsResponse,
  ComparisonResult,
  ResearchDocument,
} from "@/lib/types";
import { cn, downloadTextFile } from "@/lib/utils";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorBanner,
  FallbackNotice,
  PageContainer,
  Select,
} from "@/components/ui/primitives";

export default function ComparePage() {
  const [docs, setDocs] = React.useState<ResearchDocument[]>([]);
  const [settings, setSettings] = React.useState<AppSettingsResponse | null>(null);
  const [selectedIds, setSelectedIds] = React.useState<number[]>([]);
  const [modelName, setModelName] = React.useState("Zephyr-7B");
  const [running, setRunning] = React.useState(false);
  const [result, setResult] = React.useState<ComparisonResult | null>(null);
  const [error, setError] = React.useState("");

  React.useEffect(() => {
    Promise.all([api.listDocuments(), api.getSettings()])
      .then(([dRes, sRes]) => {
        setDocs(dRes.documents);
        setSettings(sRes);
        setModelName(sRes.active_model);
        if (dRes.documents.length >= 2) {
          setSelectedIds([dRes.documents[0].id, dRes.documents[1].id]);
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load papers"));
  }, []);

  const toggleDoc = (id: number) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const handleCompare = async () => {
    if (selectedIds.length < 2) {
      toast.warning("Select at least two papers to compare.");
      return;
    }
    setRunning(true);
    setError("");
    try {
      const res = await api.comparePapers(selectedIds, modelName);
      setResult(res.comparison);
      toast.success("Multi-paper comparison complete.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Comparison failed");
    } finally {
      setRunning(false);
    }
  };

  const chartData = React.useMemo(() => {
    const selected = docs.filter((d) => selectedIds.includes(d.id));
    return selected.map((d) => ({
      name: d.title.length > 22 ? `${d.title.slice(0, 22)}…` : d.title,
      pages: d.page_count,
      chunks: d.chunk_count,
      wordsK: Number((d.word_count / 1000).toFixed(1)),
    }));
  }, [docs, selectedIds]);

  const exportCsv = () => {
    if (!result) return;
    const headers = ["Dimension", ...result.paper_titles];
    const rows = result.comparison_table.map((r) => [
      r.dimension,
      ...result.paper_titles.map((t) => `"${(r.values_by_paper[t] || "").replace(/"/g, '""')}"`),
    ]);
    const csv = [headers.join(","), ...rows.map((r) => r.join(","))].join("\n");
    downloadTextFile(csv, "paper_comparison.csv", "text/csv");
  };

  if (docs.length < 2 && !error) {
    return (
      <PageContainer
        title="Research Paper Comparison"
        description="Compare two or more uploaded papers side-by-side across 12 academic dimensions."
      >
        <EmptyState
          icon={<GitCompareArrows className="h-6 w-6" />}
          title="Upload at least two research papers"
          description="Select two or more uploaded PDFs to generate a side-by-side comparison matrix and comparative synthesis."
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
      title="Research Paper Comparison"
      description="Side-by-side matrix separating extracted facts from each paper and AI-generated comparative interpretations."
    >
      {error ? <ErrorBanner message={error} /> : null}

      <Card>
        <CardContent className="space-y-4 p-5">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <span className="text-sm font-medium">
              Select 2 or more papers ({selectedIds.length} selected)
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
              <Button
                onClick={handleCompare}
                loading={running}
                disabled={selectedIds.length < 2}
              >
                <Sparkles className="h-4 w-4" />
                Compare Papers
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
                  <input
                    type="checkbox"
                    checked={active}
                    readOnly
                    className="mt-1 accent-violet-600"
                  />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium">{d.title}</p>
                    <p className="text-xs text-[var(--muted-foreground)]">
                      {d.page_count}p · {d.publication_year || "Year N/A"}
                    </p>
                  </div>
                </button>
              );
            })}
          </div>
        </CardContent>
      </Card>

      {chartData.length >= 2 ? (
        <Card>
          <CardHeader>
            <CardTitle>Selected Papers Quantitative Profile</CardTitle>
            <CardDescription>Pages, FAISS chunks, and word volume (thousands)</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="h-56 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
                  <XAxis dataKey="name" tick={{ fill: "var(--muted-foreground)", fontSize: 12 }} />
                  <YAxis tick={{ fill: "var(--muted-foreground)", fontSize: 12 }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "var(--card)",
                      borderColor: "var(--border)",
                      borderRadius: "8px",
                      fontSize: "12px",
                    }}
                  />
                  <Bar dataKey="pages" name="Pages" fill="#06b6d4" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="chunks" name="Chunks" fill="#8b5cf6" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="wordsK" name="Words (k)" fill="#10b981" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardContent>
        </Card>
      ) : null}

      {result ? (
        <div className="space-y-6">
          <FallbackNotice usedFallback={result.used_fallback} note={result.fallback_note} />

          {/* Extracted Paper Matrix */}
          <Card>
            <CardHeader className="flex-row flex-wrap items-center justify-between gap-3">
              <div>
                <Badge variant="green" className="mb-1">
                  Extracted Directly From Uploaded Papers
                </Badge>
                <CardTitle className="text-base">Side-by-Side Comparison Matrix</CardTitle>
              </div>
              <div className="flex gap-2">
                <Button variant="outline" size="sm" onClick={exportCsv}>
                  <Download className="h-3.5 w-3.5" />
                  CSV
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() =>
                    downloadTextFile(
                      JSON.stringify(result, null, 2),
                      "paper_comparison.json",
                      "application/json"
                    )
                  }
                >
                  <Download className="h-3.5 w-3.5" />
                  JSON
                </Button>
              </div>
            </CardHeader>
            <CardContent className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[var(--border)] bg-[var(--secondary)]/60">
                  <tr>
                    <th className="px-3 py-2.5 font-semibold w-44">Dimension</th>
                    {result.paper_titles.map((t) => (
                      <th key={t} className="px-3 py-2.5 font-semibold">
                        {t}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border)]">
                  {result.comparison_table.map((row) => (
                    <tr key={row.dimension} className="align-top">
                      <td className="px-3 py-3 font-medium text-[var(--foreground)]">
                        {row.dimension}
                      </td>
                      {result.paper_titles.map((t) => (
                        <td
                          key={t}
                          className="px-3 py-3 leading-relaxed text-[var(--muted-foreground)]"
                        >
                          {row.values_by_paper[t] || "Not stated in document"}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardContent>
          </Card>

          {/* AI Interpretations */}
          <div className="space-y-4">
            <Badge variant="purple">AI-Generated Comparative Interpretation</Badge>
            <div className="grid gap-4 md:grid-cols-2">
              <Card>
                <CardHeader>
                  <CardTitle>Key Similarities</CardTitle>
                </CardHeader>
                <CardContent>
                  <ul className="list-disc space-y-1.5 pl-4 text-sm text-[var(--muted-foreground)]">
                    {result.similarities.map((s, i) => (
                      <li key={i}>{s}</li>
                    ))}
                  </ul>
                </CardContent>
              </Card>
              <Card>
                <CardHeader>
                  <CardTitle>Key Differences</CardTitle>
                </CardHeader>
                <CardContent>
                  <ul className="list-disc space-y-1.5 pl-4 text-sm text-[var(--muted-foreground)]">
                    {result.differences.map((d, i) => (
                      <li key={i}>{d}</li>
                    ))}
                  </ul>
                </CardContent>
              </Card>
            </div>

            <Card>
              <CardHeader>
                <CardTitle>Methodological Comparison</CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm leading-relaxed text-[var(--muted-foreground)]">
                  {result.methodological_comparison}
                </p>
              </CardContent>
            </Card>

            <div className="grid gap-4 md:grid-cols-2">
              {Object.entries(result.strengths_and_weaknesses).map(([title, sw]) => (
                <Card key={title}>
                  <CardHeader>
                    <CardTitle className="line-clamp-1">{title}</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-3 text-xs">
                    <div>
                      <Badge variant="green" className="mb-1.5">
                        Strengths
                      </Badge>
                      <ul className="list-disc space-y-1 pl-4 text-[var(--muted-foreground)]">
                        {sw.strengths.map((s, i) => (
                          <li key={i}>{s}</li>
                        ))}
                      </ul>
                    </div>
                    <div>
                      <Badge variant="amber" className="mb-1.5">
                        Weaknesses
                      </Badge>
                      <ul className="list-disc space-y-1 pl-4 text-[var(--muted-foreground)]">
                        {sw.weaknesses.map((w, i) => (
                          <li key={i}>{w}</li>
                        ))}
                      </ul>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          </div>
        </div>
      ) : null}
    </PageContainer>
  );
}

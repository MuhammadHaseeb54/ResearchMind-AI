"use client";

import * as React from "react";
import Link from "next/link";
import { Download, FileSpreadsheet, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import type {
  ExportedReportRecord,
  ResearchDocument,
  SavedSummary,
} from "@/lib/types";
import { cn, formatRelativeDate } from "@/lib/utils";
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
  PageContainer,
  Select,
} from "@/components/ui/primitives";

const FORMATS = ["pdf", "docx", "md", "txt"] as const;

export default function ReportsPage() {
  const [docs, setDocs] = React.useState<ResearchDocument[]>([]);
  const [summaries, setSummaries] = React.useState<SavedSummary[]>([]);
  const [reports, setReports] = React.useState<ExportedReportRecord[]>([]);
  const [selectedDocId, setSelectedDocId] = React.useState("");
  const [selectedSumId, setSelectedSumId] = React.useState("");
  const [format, setFormat] = React.useState<(typeof FORMATS)[number]>("pdf");
  const [includeGap, setIncludeGap] = React.useState(false);
  const [includeComparison, setIncludeComparison] = React.useState(false);
  const [generating, setGenerating] = React.useState(false);
  const [latestPreview, setLatestPreview] = React.useState("");
  const [latestReportId, setLatestReportId] = React.useState<number | null>(null);
  const [error, setError] = React.useState("");

  const load = React.useCallback(async () => {
    setError("");
    try {
      const [dRes, sRes, rRes] = await Promise.all([
        api.listDocuments(),
        api.listSummaries(),
        api.listReports(),
      ]);
      setDocs(dRes.documents);
      setSummaries(sRes.summaries);
      setReports(rRes.reports);
      if (dRes.documents.length > 0 && !selectedDocId) {
        setSelectedDocId(String(dRes.documents[0].id));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load reports");
    }
  }, [selectedDocId]);

  React.useEffect(() => {
    load();
  }, [load]);

  const docSummaries = React.useMemo(
    () => summaries.filter((s) => String(s.document_id) === selectedDocId),
    [summaries, selectedDocId]
  );

  const handleGenerate = async () => {
    if (!selectedDocId) return;
    setGenerating(true);
    setError("");
    try {
      const res = await api.generateReport({
        document_id: Number(selectedDocId),
        report_format: format,
        summary_id: selectedSumId ? Number(selectedSumId) : undefined,
        include_gap: includeGap,
        include_comparison: includeComparison,
      });
      setLatestPreview(res.report.preview_markdown || "");
      setLatestReportId(res.report.id);
      toast.success(`Generated ${format.toUpperCase()} report (${res.report.filename}).`);
      const rRes = await api.listReports();
      setReports(rRes.reports);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Report generation failed");
    } finally {
      setGenerating(false);
    }
  };

  return (
    <PageContainer
      title="Reports & Exports"
      description="Compile document metadata, structured summaries, datasets, results, limitations, AI insights, and source citations into formatted PDF, DOCX, Markdown, or TXT reports."
    >
      {error ? <ErrorBanner message={error} onRetry={load} /> : null}

      <div className="grid gap-6 lg:grid-cols-5">
        <div className="space-y-5 lg:col-span-3">
          {docs.length === 0 ? (
            <EmptyState
              icon={<FileSpreadsheet className="h-6 w-6" />}
              title="Upload a research paper to export reports"
              description="Reports combine uploaded paper metadata, structured summaries, gap insights, and citations."
              action={
                <Link href="/upload">
                  <Button>Upload Research Papers</Button>
                </Link>
              }
            />
          ) : (
            <Card>
              <CardHeader>
                <CardTitle>Generate New Analysis Report</CardTitle>
                <CardDescription>Powered by ReportLab (PDF) & python-docx (DOCX)</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="space-y-1.5">
                  <label className="text-xs font-medium text-[var(--muted-foreground)]">
                    Target Paper
                  </label>
                  <Select
                    value={selectedDocId}
                    onChange={(e) => {
                      setSelectedDocId(e.target.value);
                      setSelectedSumId("");
                    }}
                  >
                    {docs.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.title} ({d.page_count}p)
                      </option>
                    ))}
                  </Select>
                </div>

                {docSummaries.length > 0 ? (
                  <div className="space-y-1.5">
                    <label className="text-xs font-medium text-[var(--muted-foreground)]">
                      Attach Saved Summary
                    </label>
                    <Select
                      value={selectedSumId}
                      onChange={(e) => setSelectedSumId(e.target.value)}
                    >
                      <option value="">Latest saved summary</option>
                      {docSummaries.map((s) => (
                        <option key={s.id} value={s.id}>
                          #{s.id} · {s.summary_type} ({s.model_name})
                        </option>
                      ))}
                    </Select>
                  </div>
                ) : null}

                <div className="space-y-1.5">
                  <label className="text-xs font-medium text-[var(--muted-foreground)]">
                    Export Format
                  </label>
                  <div className="grid grid-cols-4 gap-2">
                    {FORMATS.map((f) => (
                      <button
                        key={f}
                        type="button"
                        onClick={() => setFormat(f)}
                        className={cn(
                          "rounded-lg border py-2 text-xs font-semibold uppercase transition-all cursor-pointer",
                          format === f
                            ? "border-violet-500 bg-violet-500/15 text-violet-700 dark:text-violet-300"
                            : "border-[var(--border)] text-[var(--muted-foreground)] hover:bg-[var(--secondary)]/60"
                        )}
                      >
                        {f}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="flex flex-wrap gap-4 pt-1 text-xs">
                  <label className="flex cursor-pointer items-center gap-2">
                    <input
                      type="checkbox"
                      checked={includeGap}
                      onChange={(e) => setIncludeGap(e.target.checked)}
                      className="accent-violet-600"
                    />
                    Include latest Research Gap insights
                  </label>
                  <label className="flex cursor-pointer items-center gap-2">
                    <input
                      type="checkbox"
                      checked={includeComparison}
                      onChange={(e) => setIncludeComparison(e.target.checked)}
                      className="accent-violet-600"
                    />
                    Include latest Paper Comparison insights
                  </label>
                </div>

                <div className="flex flex-wrap items-center gap-2 pt-2">
                  <Button onClick={handleGenerate} loading={generating}>
                    <Sparkles className="h-4 w-4" />
                    Generate {format.toUpperCase()} Report
                  </Button>
                  {latestReportId ? (
                    <a href={api.getReportDownloadUrl(latestReportId)}>
                      <Button variant="cyan">
                        <Download className="h-4 w-4" />
                        Download Generated File
                      </Button>
                    </a>
                  ) : null}
                </div>
              </CardContent>
            </Card>
          )}

          {latestPreview ? (
            <Card>
              <CardHeader>
                <CardTitle>Report Content Preview</CardTitle>
              </CardHeader>
              <CardContent>
                <pre className="max-h-96 overflow-auto whitespace-pre-wrap rounded-lg border border-[var(--border)] bg-[var(--background)] p-4 font-mono text-xs leading-relaxed">
                  {latestPreview}
                </pre>
              </CardContent>
            </Card>
          ) : null}
        </div>

        {/* Saved Export History */}
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Exported Report History</CardTitle>
            <CardDescription>{reports.length} report(s) persisted on disk</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {reports.length === 0 ? (
              <p className="text-xs text-[var(--muted-foreground)]">
                No reports exported yet. Generate your first PDF or DOCX report on the left.
              </p>
            ) : (
              reports.map((r) => (
                <div
                  key={r.id}
                  className="flex items-center justify-between gap-2 rounded-lg border border-[var(--border)] bg-[var(--background)]/60 p-3"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5">
                      <Badge variant="purple">{r.report_format.toUpperCase()}</Badge>
                      <span className="truncate text-xs font-medium">{r.title}</span>
                    </div>
                    <p className="mt-1 truncate font-mono text-[10px] text-[var(--muted-foreground)]">
                      {r.filename} · {formatRelativeDate(r.created_at)}
                    </p>
                  </div>
                  {r.exists !== false ? (
                    <a href={api.getReportDownloadUrl(r.id)}>
                      <Button variant="outline" size="sm">
                        <Download className="h-3.5 w-3.5" />
                      </Button>
                    </a>
                  ) : (
                    <Badge variant="red">Missing</Badge>
                  )}
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </PageContainer>
  );
}

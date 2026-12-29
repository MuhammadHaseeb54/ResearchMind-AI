"use client";

import * as React from "react";
import Link from "next/link";
import { motion } from "framer-motion";
import {
  Activity,
  Award,
  BookOpen,
  ChevronRight,
  Compass,
  Download,
  FileSpreadsheet,
  FileText,
  FolderOpen,
  GitCompareArrows,
  Layers,
  MessageSquareText,
  RefreshCw,
  Sparkles,
  Table2,
  TrendingUp,
  UploadCloud,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "@/lib/api";
import type { DashboardResponse } from "@/lib/types";
import { cn, formatRelativeDate } from "@/lib/utils";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  ErrorBanner,
  Skeleton,
} from "@/components/ui/primitives";

export default function DashboardPage() {
  const [data, setData] = React.useState<DashboardResponse | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState("");
  const [paperFilter, setPaperFilter] = React.useState<"all" | "indexed" | "ocr">("all");
  const [chartTab, setChartTab] = React.useState<"activity" | "processing">("activity");

  const load = React.useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api.getDashboard();
      setData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    load();
  }, [load]);

  const activityData = React.useMemo(() => {
    if (!data) return [];
    const s = data.stats;
    return [
      { name: "Summaries", count: s.total_summaries },
      { name: "Chats", count: s.total_chat_sessions },
      { name: "Compare", count: s.total_comparisons },
      { name: "Gaps", count: s.total_gap_analyses },
      { name: "Extract", count: s.total_extractions },
      { name: "Reports", count: s.total_exports },
    ];
  }, [data]);

  const processingData = React.useMemo(() => {
    if (!data) return [];
    return data.recent_documents.slice(0, 7).map((d) => ({
      name: d.title.length > 16 ? `${d.title.slice(0, 16)}…` : d.title,
      pages: d.page_count,
      chunks: d.chunk_count,
    }));
  }, [data]);

  const filteredDocs = React.useMemo(() => {
    if (!data) return [];
    return data.recent_documents.filter((d) => {
      if (paperFilter === "indexed") return d.is_indexed;
      if (paperFilter === "ocr") return d.ocr_pages_count > 0;
      return true;
    });
  }, [data, paperFilter]);

  const kpiCards = data
    ? [
        {
          label: "Total Papers",
          value: data.stats.total_documents,
          sub: `${data.stats.indexed_documents} FAISS indexed · ${data.stats.total_pages} pages`,
          icon: FileText,
          tile: "from-sky-500 to-blue-600 shadow-sky-500/30",
          glow: "hover:border-sky-400/50",
        },
        {
          label: "AI Analyses",
          value: data.stats.total_analyses,
          sub: `${data.stats.total_summaries} summaries · ${data.stats.total_comparisons} compares`,
          icon: Sparkles,
          tile: "from-fuchsia-500 to-pink-600 shadow-fuchsia-500/30",
          glow: "hover:border-fuchsia-400/50",
        },
        {
          label: "Vector Chunks",
          value: data.vector_stats.total_chunks,
          sub: `${data.vector_stats.dimension || 256}d neural semantic index`,
          icon: Layers,
          tile: "from-emerald-500 to-teal-500 shadow-emerald-500/30",
          glow: "hover:border-emerald-400/50",
        },
        {
          label: "Reports & Chats",
          value: data.stats.total_exports + data.stats.total_chat_messages,
          sub: `${data.stats.total_exports} exports · ${data.stats.total_chat_messages} RAG turns`,
          icon: FileSpreadsheet,
          tile: "from-amber-500 to-orange-500 shadow-amber-500/30",
          glow: "hover:border-amber-400/50",
        },
      ]
    : [];

  const workspaceHubs = data
    ? [
        {
          href: "/library",
          title: "Research Library",
          subtitle: `${data.stats.total_documents} papers · ${data.stats.total_pages} pages`,
          tint: "from-sky-500/18 via-blue-500/10 to-transparent border-sky-400/30 hover:border-sky-400/60",
          iconColor: "text-sky-400",
        },
        {
          href: "/summarization",
          title: "AI Summaries",
          subtitle: `${data.stats.total_summaries} saved analyses`,
          tint: "from-violet-500/22 via-purple-500/12 to-transparent border-violet-400/30 hover:border-violet-400/60",
          iconColor: "text-violet-400",
        },
        {
          href: "/chat",
          title: "RAG Chat Hub",
          subtitle: `${data.stats.total_chat_sessions} sessions · ${data.stats.total_chat_messages} turns`,
          tint: "from-cyan-500/18 via-indigo-500/10 to-transparent border-cyan-400/30 hover:border-cyan-400/60",
          iconColor: "text-cyan-400",
        },
        {
          href: "/reports",
          title: "Insights & Exports",
          subtitle: `${data.stats.total_gap_analyses} gaps · ${data.stats.total_exports} reports`,
          tint: "from-emerald-500/18 via-teal-500/10 to-transparent border-emerald-400/30 hover:border-emerald-400/60",
          iconColor: "text-emerald-400",
        },
      ]
    : [];

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.22 }}
      className="space-y-6"
    >
      {error ? <ErrorBanner message={error} onRetry={load} /> : null}

      {/* Hero Welcome Banner */}
      <div className="hero-glass relative overflow-hidden rounded-2xl border border-[var(--border)] p-6 shadow-lg">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="purple">ResearchMind AI Workspace</Badge>
              {data ? (
                <Badge variant={data.has_hf_token ? "green" : "amber"}>
                  {data.has_hf_token ? "HuggingFace LLM Live" : "Local Neural + Extractive Mode"}
                </Badge>
              ) : null}
            </div>
            <h1 className="bg-gradient-to-r from-sky-400 via-violet-400 to-fuchsia-400 bg-clip-text text-2xl font-bold tracking-tight text-transparent sm:text-3xl light:from-violet-700 light:via-indigo-600 light:to-cyan-600">
              Welcome back, Researcher!
            </h1>
            <p className="max-w-2xl text-sm text-[var(--muted-foreground)]">
              Upload academic PDFs, query your FAISS semantic index with verified page citations, compare methodologies, and export structured reports — all in one command center.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <Button variant="outline" size="sm" onClick={load} loading={loading}>
              <RefreshCw className="h-3.5 w-3.5" />
              Sync
            </Button>
            <Link
              href="/chat"
              className="inline-flex h-9 items-center gap-2 rounded-xl border border-cyan-400/35 bg-cyan-500/15 px-4 text-xs font-semibold text-cyan-700 dark:text-cyan-200 hover:bg-cyan-500/25 transition-colors"
            >
              <MessageSquareText className="h-4 w-4" />
              Ask Papers
            </Link>
            <Link
              href="/upload"
              className="cta-gradient inline-flex h-9 items-center gap-2 rounded-xl px-4 text-xs font-semibold text-white shadow-md shadow-violet-500/25 hover:opacity-92 transition-all"
            >
              <UploadCloud className="h-4 w-4" />
              Upload PDFs
            </Link>
            <div className="hidden xl:flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-violet-500 to-indigo-600 text-white shadow-lg shadow-violet-500/30">
              <Award className="h-6 w-6" />
            </div>
          </div>
        </div>
      </div>

      {/* 4 Vibrant KPI Tiles */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {loading || !data
          ? Array.from({ length: 4 }).map((_, i) => (
              <Card key={i}>
                <CardContent className="p-5 space-y-3">
                  <Skeleton className="h-10 w-10 rounded-xl" />
                  <Skeleton className="h-8 w-16" />
                  <Skeleton className="h-3 w-36" />
                </CardContent>
              </Card>
            ))
          : kpiCards.map((kpi) => {
              const Icon = kpi.icon;
              return (
                <Card
                  key={kpi.label}
                  className={cn(
                    "backdrop-blur-md transition-all duration-200 hover:-translate-y-0.5 hover:shadow-lg",
                    kpi.glow
                  )}
                >
                  <CardContent className="p-5">
                    <div className="flex items-start justify-between">
                      <div
                        className={cn(
                          "flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br text-white shadow-md",
                          kpi.tile
                        )}
                      >
                        <Icon className="h-5 w-5" />
                      </div>
                      <TrendingUp className="h-4 w-4 text-emerald-400 opacity-80" />
                    </div>
                    <div className="mt-4 text-3xl font-bold tracking-tight">
                      {kpi.value}
                    </div>
                    <div className="mt-0.5 text-xs font-medium text-[var(--foreground)]">
                      {kpi.label}
                    </div>
                    <p className="mt-1 text-[11px] text-emerald-600 dark:text-emerald-400/90">
                      {kpi.sub}
                    </p>
                  </CardContent>
                </Card>
              );
            })}
      </div>

      {/* Color-Tinted Workspace Hubs Row */}
      {workspaceHubs.length > 0 ? (
        <div className="space-y-2.5">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-[var(--muted-foreground)]">
            <FolderOpen className="h-3.5 w-3.5 text-violet-400" />
            Workspace Hubs
          </div>
          <div className="grid gap-3.5 sm:grid-cols-2 xl:grid-cols-4">
            {workspaceHubs.map((hub) => (
              <Link key={hub.href} href={hub.href} className="group">
                <div
                  className={cn(
                    "flex items-center justify-between rounded-xl border bg-gradient-to-r p-4 backdrop-blur-md transition-all hover:-translate-y-0.5",
                    hub.tint
                  )}
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <FolderOpen className={cn("h-5 w-5 shrink-0", hub.iconColor)} />
                    <div className="min-w-0">
                      <p className="truncate text-sm font-semibold text-[var(--foreground)]">
                        {hub.title}
                      </p>
                      <p className="truncate text-xs text-[var(--muted-foreground)]">
                        {hub.subtitle}
                      </p>
                    </div>
                  </div>
                  <ChevronRight className="h-4 w-4 shrink-0 text-[var(--muted-foreground)] transition-transform group-hover:translate-x-0.5" />
                </div>
              </Link>
            ))}
          </div>
        </div>
      ) : null}

      {/* Main 8/4 Efficient Operational Layout */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left Main Column (8 cols): Interactive Papers + Tabbed Analytics */}
        <div className="space-y-6 lg:col-span-8">
          {/* Interactive Recent Papers with 1-Click Actions */}
          <Card className="backdrop-blur-md">
            <CardHeader className="flex-row flex-wrap items-center justify-between gap-3">
              <div>
                <CardTitle className="text-base">Recent Research Papers</CardTitle>
                <CardDescription>
                  Jump straight into summarization, RAG chat, or structured extraction
                </CardDescription>
              </div>
              <div className="flex items-center gap-2">
                <div className="flex rounded-lg border border-[var(--border)] p-0.5 text-xs">
                  {(["all", "indexed", "ocr"] as const).map((f) => (
                    <button
                      key={f}
                      type="button"
                      onClick={() => setPaperFilter(f)}
                      className={cn(
                        "rounded-md px-2.5 py-1 capitalize cursor-pointer transition-colors",
                        paperFilter === f
                          ? "bg-[var(--primary)] text-white"
                          : "text-[var(--muted-foreground)] hover:text-[var(--foreground)]"
                      )}
                    >
                      {f}
                    </button>
                  ))}
                </div>
                <Link
                  href="/library"
                  className="text-xs font-medium text-cyan-600 dark:text-cyan-400 hover:underline"
                >
                  View all
                </Link>
              </div>
            </CardHeader>
            <CardContent className="space-y-3">
              {data && filteredDocs.length > 0 ? (
                filteredDocs.slice(0, 5).map((doc) => (
                  <div
                    key={doc.id}
                    className="group flex flex-col gap-3 rounded-xl border border-[var(--border)] bg-[var(--background)]/55 p-4 transition-all hover:border-violet-400/50 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="truncate text-sm font-semibold text-[var(--foreground)]">
                          {doc.title}
                        </p>
                        <Badge variant={doc.is_indexed ? "green" : "amber"}>
                          {doc.is_indexed ? "FAISS Ready" : "Parsed"}
                        </Badge>
                      </div>
                      <p className="truncate text-xs text-[var(--muted-foreground)]">
                        {doc.authors || doc.filename}
                        {doc.publication_year ? ` · ${doc.publication_year}` : ""} · {doc.page_count}p ·{" "}
                        {doc.chunk_count} chunks · {formatRelativeDate(doc.created_at)}
                      </p>
                    </div>
                    <div className="flex shrink-0 items-center gap-1.5">
                      <Link href={`/summarization?doc=${doc.id}`}>
                        <Button variant="outline" size="sm">
                          <FileText className="h-3.5 w-3.5 text-fuchsia-400" />
                          Summarize
                        </Button>
                      </Link>
                      <Link href={`/chat?doc=${doc.id}`}>
                        <Button variant="outline" size="sm">
                          <MessageSquareText className="h-3.5 w-3.5 text-cyan-400" />
                          Chat
                        </Button>
                      </Link>
                      <Link href={`/extraction?doc=${doc.id}`}>
                        <Button variant="ghost" size="icon" title="Extract metadata">
                          <Table2 className="h-4 w-4 text-emerald-400" />
                        </Button>
                      </Link>
                    </div>
                  </div>
                ))
              ) : (
                <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-[var(--border)] py-10 text-center">
                  <BookOpen className="mb-2 h-7 w-7 text-violet-400 opacity-75" />
                  <p className="text-sm font-medium">No papers match this filter yet</p>
                  <p className="mt-1 text-xs text-[var(--muted-foreground)]">
                    Upload your first academic PDF to activate instant summaries and RAG Q&A.
                  </p>
                  <Link href="/upload" className="mt-4">
                    <Button size="sm">
                      <UploadCloud className="h-3.5 w-3.5" />
                      Upload PDF Paper
                    </Button>
                  </Link>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Compact Tabbed Analytics Card */}
          <Card className="backdrop-blur-md">
            <CardHeader className="flex-row flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle className="text-base">Research Analytics</CardTitle>
                <CardDescription>
                  Switch between completed AI workflows and FAISS chunk density per paper
                </CardDescription>
              </div>
              <div className="flex rounded-lg border border-[var(--border)] p-0.5 text-xs">
                <button
                  type="button"
                  onClick={() => setChartTab("activity")}
                  className={cn(
                    "rounded-md px-3 py-1 cursor-pointer",
                    chartTab === "activity"
                      ? "bg-[var(--primary)] text-white"
                      : "text-[var(--muted-foreground)]"
                  )}
                >
                  AI Activity
                </button>
                <button
                  type="button"
                  onClick={() => setChartTab("processing")}
                  className={cn(
                    "rounded-md px-3 py-1 cursor-pointer",
                    chartTab === "processing"
                      ? "bg-[var(--primary)] text-white"
                      : "text-[var(--muted-foreground)]"
                  )}
                >
                  Pages & Chunks
                </button>
              </div>
            </CardHeader>
            <CardContent>
              {chartTab === "activity" ? (
                data && activityData.some((d) => d.count > 0) ? (
                  <div className="h-60 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={activityData}>
                        <defs>
                          <linearGradient id="rmBarGrad" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="0%" stopColor="#a855f7" stopOpacity={0.95} />
                            <stop offset="100%" stopColor="#06b6d4" stopOpacity={0.75} />
                          </linearGradient>
                        </defs>
                        <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
                        <XAxis dataKey="name" tick={{ fill: "var(--muted-foreground)", fontSize: 12 }} />
                        <YAxis allowDecimals={false} tick={{ fill: "var(--muted-foreground)", fontSize: 12 }} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "var(--card-solid)",
                            borderColor: "var(--border)",
                            borderRadius: "10px",
                            fontSize: "12px",
                          }}
                        />
                        <Bar dataKey="count" fill="url(#rmBarGrad)" radius={[8, 8, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                ) : (
                  <div className="flex h-52 items-center justify-center text-xs text-[var(--muted-foreground)]">
                    Run a summary, RAG chat, comparison, or gap analysis to visualize activity.
                  </div>
                )
              ) : data && processingData.length > 0 ? (
                <div className="h-60 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={processingData}>
                      <defs>
                        <linearGradient id="rmChunksArea" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#8b5cf6" stopOpacity={0.5} />
                          <stop offset="95%" stopColor="#8b5cf6" stopOpacity={0.02} />
                        </linearGradient>
                        <linearGradient id="rmPagesArea" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor="#06b6d4" stopOpacity={0.45} />
                          <stop offset="95%" stopColor="#06b6d4" stopOpacity={0.02} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
                      <XAxis dataKey="name" tick={{ fill: "var(--muted-foreground)", fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fill: "var(--muted-foreground)", fontSize: 12 }} />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: "var(--card-solid)",
                          borderColor: "var(--border)",
                          borderRadius: "10px",
                          fontSize: "12px",
                        }}
                      />
                      <Area
                        type="monotone"
                        dataKey="chunks"
                        name="FAISS Chunks"
                        stroke="#8b5cf6"
                        strokeWidth={2}
                        fill="url(#rmChunksArea)"
                      />
                      <Area
                        type="monotone"
                        dataKey="pages"
                        name="Pages"
                        stroke="#06b6d4"
                        strokeWidth={2}
                        fill="url(#rmPagesArea)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="flex h-52 items-center justify-center text-xs text-[var(--muted-foreground)]">
                  Upload PDFs to inspect extracted pages and FAISS chunk indexing density.
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Right Command Rail (4 cols): Pipeline Health + Vivid Quick Actions + Recent Reports */}
        <div className="space-y-6 lg:col-span-4">
          {/* AI Pipeline Health & Readiness */}
          <Card className="backdrop-blur-md">
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-base">
                <Activity className="h-4 w-4 text-cyan-400" />
                AI Pipeline Status
              </CardTitle>
              <CardDescription>Live backend services connected to this workspace</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5 text-xs">
              {[
                {
                  name: "Python FastAPI Backend",
                  detail: data ? "Connected (port 8000)" : "Checking...",
                  ok: Boolean(data),
                  color: data ? "bg-emerald-400" : "bg-red-400",
                },
                {
                  name: "Neural Embeddings",
                  detail: data?.embedding_backend || "Lazy",
                  ok: true,
                  color: "bg-cyan-400",
                },
                {
                  name: "OCR Scanned PDF Engine",
                  detail: data?.ocr_backend || "Ready",
                  ok: true,
                  color: "bg-violet-400",
                },
                {
                  name: "HuggingFace LLM Token",
                  detail: data?.has_hf_token
                    ? `Live (${data.active_model})`
                    : "Not set — configure in Settings",
                  ok: Boolean(data?.has_hf_token),
                  color: data?.has_hf_token ? "bg-emerald-400" : "bg-amber-400",
                },
              ].map((row) => (
                <div
                  key={row.name}
                  className="flex items-center justify-between gap-2 rounded-xl border border-[var(--border)] bg-[var(--background)]/55 px-3.5 py-2.5"
                >
                  <div className="min-w-0">
                    <p className="font-medium text-[var(--foreground)]">{row.name}</p>
                    <p className="truncate font-mono text-[10px] text-[var(--muted-foreground)]">
                      {row.detail}
                    </p>
                  </div>
                  <span className={cn("h-2.5 w-2.5 shrink-0 rounded-full shadow-sm", row.color)} />
                </div>
              ))}
            </CardContent>
          </Card>

          {/* Vibrant Quick Actions Stack */}
          <Card className="backdrop-blur-md">
            <CardHeader>
              <CardTitle className="text-base">Quick Actions</CardTitle>
              <CardDescription>Launch core research workflows in one click</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2.5">
              <Link
                href="/upload"
                className="flex w-full items-center gap-2.5 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-4 py-2.5 text-xs font-semibold text-white shadow-sm hover:opacity-92 transition-all"
              >
                <UploadCloud className="h-4 w-4" />
                Upload New Research Paper
              </Link>
              <Link
                href="/chat"
                className="flex w-full items-center gap-2.5 rounded-xl bg-gradient-to-r from-cyan-600 to-sky-500 px-4 py-2.5 text-xs font-semibold text-white shadow-sm hover:opacity-92 transition-all"
              >
                <MessageSquareText className="h-4 w-4" />
                Start Cited RAG Chat
              </Link>
              <Link
                href="/compare"
                className="flex w-full items-center gap-2.5 rounded-xl bg-gradient-to-r from-violet-600 to-fuchsia-600 px-4 py-2.5 text-xs font-semibold text-white shadow-sm hover:opacity-92 transition-all"
              >
                <GitCompareArrows className="h-4 w-4" />
                Compare Multiple Papers
              </Link>
              <Link
                href="/gaps"
                className="flex w-full items-center gap-2.5 rounded-xl bg-gradient-to-r from-emerald-600 to-teal-500 px-4 py-2.5 text-xs font-semibold text-white shadow-sm hover:opacity-92 transition-all"
              >
                <Compass className="h-4 w-4" />
                Run Research Gap Analyzer
              </Link>
            </CardContent>
          </Card>

          {/* Recent Reports & Activity */}
          <Card className="backdrop-blur-md">
            <CardHeader className="flex-row items-center justify-between">
              <div>
                <CardTitle className="text-base">Recent Reports</CardTitle>
                <CardDescription>Instant PDF / DOCX / MD downloads</CardDescription>
              </div>
              <Link
                href="/reports"
                className="text-xs font-medium text-cyan-600 dark:text-cyan-400 hover:underline"
              >
                All
              </Link>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {data && data.recent_reports.length > 0 ? (
                data.recent_reports.slice(0, 4).map((r) => (
                  <div
                    key={r.id}
                    className="flex items-center justify-between gap-2 rounded-xl border border-[var(--border)] bg-[var(--background)]/55 p-3"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-xs font-medium">{r.title}</p>
                      <p className="text-[10px] text-[var(--muted-foreground)]">
                        {r.report_format.toUpperCase()} · {formatRelativeDate(r.created_at)}
                      </p>
                    </div>
                    {r.exists ? (
                      <a href={api.getReportDownloadUrl(r.id)}>
                        <Button variant="ghost" size="icon" aria-label="Download report">
                          <Download className="h-3.5 w-3.5 text-cyan-400" />
                        </Button>
                      </a>
                    ) : null}
                  </div>
                ))
              ) : (
                <p className="text-xs text-[var(--muted-foreground)]">
                  No reports exported yet. Generate one from Reports & Exports.
                </p>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </motion.div>
  );
}

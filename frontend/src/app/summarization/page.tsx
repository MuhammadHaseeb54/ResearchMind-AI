"use client";

import * as React from "react";
import Link from "next/link";
import {
  BookOpen,
  Copy,
  Download,
  FileText,
  History,
  Save,
  Sparkles,
} from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import type {
  AppSettingsResponse,
  ResearchDocument,
  SavedSummary,
  StructuredSummary,
} from "@/lib/types";
import { downloadTextFile, formatRelativeDate } from "@/lib/utils";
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
  Input,
  PageContainer,
  Select,
  Textarea,
} from "@/components/ui/primitives";

export default function SummarizationPage() {
  const [tab, setTab] = React.useState<"pdf" | "title" | "history">("pdf");
  const [docs, setDocs] = React.useState<ResearchDocument[]>([]);
  const [settings, setSettings] = React.useState<AppSettingsResponse | null>(null);
  const [savedSummaries, setSavedSummaries] = React.useState<SavedSummary[]>([]);
  const [error, setError] = React.useState("");

  // PDF Summarization state
  const [selectedDocId, setSelectedDocId] = React.useState<string>("");
  const [summaryType, setSummaryType] = React.useState("Detailed Summary");
  const [modelName, setModelName] = React.useState("Zephyr-7B");
  const [generating, setGenerating] = React.useState(false);
  const [resultId, setResultId] = React.useState<number | null>(null);
  const [structured, setStructured] = React.useState<StructuredSummary | null>(null);
  const [editableMd, setEditableMd] = React.useState("");
  const [savingEdit, setSavingEdit] = React.useState(false);

  // Preserved Legacy Title Summarizer state
  const [predefinedPaper, setPredefinedPaper] = React.useState("Attention Is All You Need");
  const [customTitle, setCustomTitle] = React.useState("");
  const [legacyStyle, setLegacyStyle] = React.useState("Simple");
  const [titleResult, setTitleResult] = React.useState<{
    markdown: string;
    usedFallback: boolean;
    note: string;
  } | null>(null);

  const load = React.useCallback(async () => {
    setError("");
    try {
      const [dRes, sRes, hRes] = await Promise.all([
        api.listDocuments(),
        api.getSettings(),
        api.listSummaries(),
      ]);
      setDocs(dRes.documents);
      setSettings(sRes);
      setSavedSummaries(hRes.summaries);
      setModelName(sRes.active_model);
      if (dRes.documents.length > 0 && !selectedDocId) {
        const docParam =
          typeof window !== "undefined"
            ? new URLSearchParams(window.location.search).get("doc")
            : null;
        const matched = docParam
          ? dRes.documents.find((d) => String(d.id) === docParam)
          : null;
        setSelectedDocId(String(matched ? matched.id : dRes.documents[0].id));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load summarization studio");
    }
  }, [selectedDocId]);

  React.useEffect(() => {
    load();
  }, [load]);

  const handleSummarizePdf = async () => {
    if (!selectedDocId) return;
    setGenerating(true);
    setError("");
    try {
      const res = await api.summarizeDocument(Number(selectedDocId), summaryType, modelName);
      setResultId(res.summary_id);
      setStructured(res.structured);
      setEditableMd(res.rendered_markdown);
      toast.success("Structured summary generated and saved.");
      const h = await api.listSummaries();
      setSavedSummaries(h.summaries);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Summarization failed");
    } finally {
      setGenerating(false);
    }
  };

  const handleSummarizeTitle = async () => {
    const title =
      predefinedPaper === "Custom Paper (Enter Below)" ? customTitle.trim() : predefinedPaper;
    if (!title) {
      toast.warning("Enter a research paper title.");
      return;
    }
    setGenerating(true);
    setError("");
    try {
      const res = await api.summarizeByTitle(title, legacyStyle, modelName);
      setTitleResult({
        markdown: res.rendered_markdown,
        usedFallback: res.used_fallback,
        note: res.fallback_note,
      });
      toast.success("Title summary generated.");
      const h = await api.listSummaries();
      setSavedSummaries(h.summaries);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Title summarization failed");
    } finally {
      setGenerating(false);
    }
  };

  const handleSaveMarkdown = async () => {
    if (!resultId) return;
    setSavingEdit(true);
    try {
      await api.updateSummary(resultId, editableMd);
      toast.success("Saved edited summary to database.");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Save failed");
    } finally {
      setSavingEdit(false);
    }
  };

  const copyText = (text: string) => {
    navigator.clipboard.writeText(text);
    toast.success("Copied to clipboard.");
  };

  return (
    <PageContainer
      title="AI Summarization Studio"
      description="Run hierarchical, 12-dimension document-grounded summarization on uploaded PDFs, or use the preserved Quick Title mode."
    >
      {error ? <ErrorBanner message={error} onRetry={load} /> : null}

      {/* Tabs */}
      <div className="flex flex-wrap gap-2">
        <Button
          variant={tab === "pdf" ? "primary" : "outline"}
          size="sm"
          onClick={() => setTab("pdf")}
        >
          <FileText className="h-3.5 w-3.5" />
          PDF Hierarchical Summary
        </Button>
        <Button
          variant={tab === "title" ? "primary" : "outline"}
          size="sm"
          onClick={() => setTab("title")}
        >
          <Sparkles className="h-3.5 w-3.5" />
          Quick Title Mode (Original)
        </Button>
        <Button
          variant={tab === "history" ? "primary" : "outline"}
          size="sm"
          onClick={() => setTab("history")}
        >
          <History className="h-3.5 w-3.5" />
          Saved Summaries ({savedSummaries.length})
        </Button>
      </div>

      {/* Tab 1: PDF Hierarchical Summarization */}
      {tab === "pdf" ? (
        docs.length === 0 ? (
          <EmptyState
            icon={<BookOpen className="h-6 w-6" />}
            title="Upload a research paper first"
            description="PDF hierarchical summarization grounds every section in your uploaded document pages."
            action={
              <Link href="/upload">
                <Button>Upload Research Papers</Button>
              </Link>
            }
          />
        ) : (
          <div className="space-y-6">
            <Card>
              <CardContent className="grid gap-4 p-5 md:grid-cols-4">
                <div className="md:col-span-2 space-y-1.5">
                  <label className="text-xs font-medium text-[var(--muted-foreground)]">
                    Research Paper
                  </label>
                  <Select
                    value={selectedDocId}
                    onChange={(e) => setSelectedDocId(e.target.value)}
                  >
                    {docs.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.title} ({d.page_count}p)
                      </option>
                    ))}
                  </Select>
                </div>
                <div className="space-y-1.5">
                  <label className="text-xs font-medium text-[var(--muted-foreground)]">
                    Summary Style
                  </label>
                  <Select
                    value={summaryType}
                    onChange={(e) => setSummaryType(e.target.value)}
                  >
                    {(settings?.summary_styles || [
                      "Quick Summary",
                      "Detailed Summary",
                      "Technical Summary",
                      "Beginner-Friendly Summary",
                      "Executive Summary",
                      "Section-Wise Summary",
                    ]).map((st) => (
                      <option key={st} value={st}>
                        {st}
                      </option>
                    ))}
                  </Select>
                </div>
                <div className="space-y-1.5">
                  <label className="text-xs font-medium text-[var(--muted-foreground)]">
                    AI Model
                  </label>
                  <Select value={modelName} onChange={(e) => setModelName(e.target.value)}>
                    {(settings?.models || []).map((m) => (
                      <option key={m.display_name} value={m.display_name}>
                        {m.display_name}
                      </option>
                    ))}
                  </Select>
                </div>
                <div className="md:col-span-4 flex justify-end">
                  <Button onClick={handleSummarizePdf} loading={generating}>
                    <Sparkles className="h-4 w-4" />
                    Generate Structured Summary
                  </Button>
                </div>
              </CardContent>
            </Card>

            {structured ? (
              <div className="space-y-5">
                <FallbackNotice
                  usedFallback={structured.used_fallback}
                  note={structured.fallback_note}
                />

                <Card className="border-violet-500/30">
                  <CardHeader className="flex-row flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2 mb-1">
                        <Badge variant="purple">{structured.summary_type}</Badge>
                        <Badge variant="green">
                          Document-Grounded · {structured.supporting_pages.length} pages
                        </Badge>
                      </div>
                      <CardTitle className="text-lg">{structured.paper_title}</CardTitle>
                    </div>
                    <div className="flex items-center gap-2">
                      <Button variant="outline" size="sm" onClick={() => copyText(editableMd)}>
                        <Copy className="h-3.5 w-3.5" />
                        Copy
                      </Button>
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() =>
                          downloadTextFile(
                            editableMd,
                            `${structured.paper_title.slice(0, 40).replace(/\W+/g, "_")}_summary.md`,
                            "text/markdown"
                          )
                        }
                      >
                        <Download className="h-3.5 w-3.5" />
                        Export MD
                      </Button>
                    </div>
                  </CardHeader>
                  <CardContent>
                    <p className="text-sm leading-relaxed text-[var(--foreground)]">
                      {structured.executive_overview}
                    </p>
                  </CardContent>
                </Card>

                <div className="grid gap-4 md:grid-cols-2">
                  {[
                    { title: "1. Research Problem", body: structured.research_problem },
                    { title: "2. Research Objectives", body: structured.research_objectives },
                    { title: "4. Research Methodology", body: structured.research_methodology },
                    { title: "6. Dataset Information", body: structured.dataset_information },
                    { title: "7. Experimental Setup", body: structured.experimental_setup },
                    { title: "9. Important Results", body: structured.important_results },
                    { title: "12. Overall Significance", body: structured.overall_significance },
                  ].map((sec) => (
                    <Card key={sec.title}>
                      <CardHeader>
                        <CardTitle>{sec.title}</CardTitle>
                      </CardHeader>
                      <CardContent>
                        <p className="text-sm leading-relaxed text-[var(--muted-foreground)]">
                          {sec.body}
                        </p>
                      </CardContent>
                    </Card>
                  ))}

                  {[
                    { title: "3. Main Contributions", items: structured.main_contributions },
                    { title: "5. Algorithms & Models", items: structured.algorithms_and_models },
                    { title: "8. Evaluation Metrics", items: structured.evaluation_metrics },
                    { title: "10. Limitations", items: structured.limitations },
                    { title: "11. Future Research Directions", items: structured.future_research_directions },
                  ].map((sec) => (
                    <Card key={sec.title}>
                      <CardHeader>
                        <CardTitle>{sec.title}</CardTitle>
                      </CardHeader>
                      <CardContent>
                        {sec.items.length > 0 ? (
                          <ul className="list-disc space-y-1.5 pl-4 text-sm text-[var(--muted-foreground)]">
                            {sec.items.map((it, idx) => (
                              <li key={idx}>{it}</li>
                            ))}
                          </ul>
                        ) : (
                          <p className="text-xs text-[var(--muted-foreground)]">
                            Not explicitly stated in the provided text.
                          </p>
                        )}
                      </CardContent>
                    </Card>
                  ))}
                </div>

                {structured.section_summaries.length > 0 ? (
                  <Card>
                    <CardHeader>
                      <CardTitle>Section-Wise Breakdown</CardTitle>
                      <CardDescription>Hierarchical summaries preserving source page ranges</CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-3">
                      {structured.section_summaries.map((s, idx) => (
                        <div
                          key={idx}
                          className="rounded-lg border border-[var(--border)] bg-[var(--background)]/60 p-3.5"
                        >
                          <div className="mb-1 flex items-center justify-between gap-2">
                            <span className="text-sm font-semibold">{s.heading}</span>
                            {s.page_range ? <Badge variant="cyan">Pages {s.page_range}</Badge> : null}
                          </div>
                          <p className="text-xs leading-relaxed text-[var(--muted-foreground)]">
                            {s.summary}
                          </p>
                        </div>
                      ))}
                    </CardContent>
                  </Card>
                ) : null}

                {/* Editable Markdown */}
                <Card>
                  <CardHeader className="flex-row items-center justify-between">
                    <div>
                      <CardTitle>Editable Summary Markdown</CardTitle>
                      <CardDescription>Refine notes and persist changes back to SQLite</CardDescription>
                    </div>
                    <Button size="sm" onClick={handleSaveMarkdown} loading={savingEdit}>
                      <Save className="h-3.5 w-3.5" />
                      Save Edits
                    </Button>
                  </CardHeader>
                  <CardContent>
                    <Textarea
                      value={editableMd}
                      onChange={(e) => setEditableMd(e.target.value)}
                      className="min-h-[260px] font-mono text-xs"
                    />
                  </CardContent>
                </Card>
              </div>
            ) : null}
          </div>
        )
      ) : null}

      {/* Tab 2: Preserved Legacy Quick Title Summarizer */}
      {tab === "title" ? (
        <div className="space-y-5">
          <Card>
            <CardHeader>
              <CardTitle>Quick Title Summarizer (Preserved Original Mode)</CardTitle>
              <CardDescription>
                Uses Zephyr-7B, Flan-T5, Mistral-7B, or modern HuggingFace models on landmark or custom paper titles.
              </CardDescription>
            </CardHeader>
            <CardContent className="grid gap-4 md:grid-cols-3">
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-[var(--muted-foreground)]">
                  Predefined Research Paper
                </label>
                <Select
                  value={predefinedPaper}
                  onChange={(e) => setPredefinedPaper(e.target.value)}
                >
                  {(settings?.predefined_papers || [
                    "Attention Is All You Need",
                    "BERT: Pre-training of Deep Bidirectional Transformers",
                    "Custom Paper (Enter Below)",
                  ]).map((p) => (
                    <option key={p} value={p}>
                      {p}
                    </option>
                  ))}
                </Select>
              </div>
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-[var(--muted-foreground)]">Style</label>
                <Select value={legacyStyle} onChange={(e) => setLegacyStyle(e.target.value)}>
                  {(settings?.legacy_summary_styles || ["Simple", "Technical", "Beginner-friendly"]).map(
                    (s) => (
                      <option key={s} value={s}>
                        {s}
                      </option>
                    )
                  )}
                </Select>
              </div>
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-[var(--muted-foreground)]">Model</label>
                <Select value={modelName} onChange={(e) => setModelName(e.target.value)}>
                  {(settings?.models || []).map((m) => (
                    <option key={m.display_name} value={m.display_name}>
                      {m.display_name}
                    </option>
                  ))}
                </Select>
              </div>
              {predefinedPaper === "Custom Paper (Enter Below)" ? (
                <div className="md:col-span-3 space-y-1.5">
                  <label className="text-xs font-medium text-[var(--muted-foreground)]">
                    Custom Paper Title
                  </label>
                  <Input
                    value={customTitle}
                    onChange={(e) => setCustomTitle(e.target.value)}
                    placeholder="Enter any research paper title..."
                  />
                </div>
              ) : null}
              <div className="md:col-span-3 flex justify-end">
                <Button onClick={handleSummarizeTitle} loading={generating}>
                  <Sparkles className="h-4 w-4" />
                  Generate Title Summary
                </Button>
              </div>
            </CardContent>
          </Card>

          {titleResult ? (
            <Card>
              <CardHeader className="flex-row items-center justify-between">
                <Badge variant="amber">General AI Knowledge — No PDF Attached</Badge>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => copyText(titleResult.markdown)}
                >
                  <Copy className="h-3.5 w-3.5" />
                  Copy
                </Button>
              </CardHeader>
              <CardContent className="space-y-3">
                <FallbackNotice usedFallback={titleResult.usedFallback} note={titleResult.note} />
                <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed">
                  {titleResult.markdown}
                </pre>
              </CardContent>
            </Card>
          ) : null}
        </div>
      ) : null}

      {/* Tab 3: Saved Summaries */}
      {tab === "history" ? (
        savedSummaries.length === 0 ? (
          <EmptyState
            icon={<History className="h-6 w-6" />}
            title="No saved summaries yet"
            description="Generated summaries are persisted in SQLite and appear here automatically."
          />
        ) : (
          <div className="space-y-4">
            {savedSummaries.map((s) => (
              <Card key={s.id}>
                <CardHeader className="flex-row flex-wrap items-center justify-between gap-2">
                  <div>
                    <CardTitle className="text-base">{s.paper_title}</CardTitle>
                    <CardDescription>
                      {s.summary_type} · {s.model_name} · {formatRelativeDate(s.created_at)}
                    </CardDescription>
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge variant={s.is_grounded ? "green" : "purple"}>
                      {s.is_grounded ? "PDF-Grounded" : "Title Mode"}
                    </Badge>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() =>
                        downloadTextFile(s.rendered_markdown, `summary_${s.id}.md`, "text/markdown")
                      }
                    >
                      <Download className="h-3.5 w-3.5" />
                      MD
                    </Button>
                  </div>
                </CardHeader>
                <CardContent>
                  <pre className="max-h-64 overflow-auto whitespace-pre-wrap rounded-lg border border-[var(--border)] bg-[var(--background)] p-3 font-sans text-xs leading-relaxed">
                    {s.rendered_markdown}
                  </pre>
                </CardContent>
              </Card>
            ))}
          </div>
        )
      ) : null}
    </PageContainer>
  );
}

"use client";

import * as React from "react";
import { Copy, Download, FileText, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import type {
  AppSettingsResponse,
  AssistantResponse,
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
  ErrorBanner,
  FallbackNotice,
  PageContainer,
  Select,
  Textarea,
} from "@/components/ui/primitives";

const DEFAULT_MODES = [
  "Explain Technical Concept",
  "Explain Research Methodology",
  "Simplify Complex Paragraph",
  "Generate Viva Questions",
  "Generate MCQs with Answers",
  "Generate Presentation Outline",
  "Generate Literature Review Draft",
  "Suggest Potential Research Topics",
  "Explain Mathematical Equation",
  "Explain Research Findings",
];

export default function AssistantPage() {
  const [docs, setDocs] = React.useState<ResearchDocument[]>([]);
  const [settings, setSettings] = React.useState<AppSettingsResponse | null>(null);
  const [mode, setMode] = React.useState(DEFAULT_MODES[0]);
  const [modelName, setModelName] = React.useState("Zephyr-7B");
  const [useRag, setUseRag] = React.useState(true);
  const [selectedDocIds, setSelectedDocIds] = React.useState<number[]>([]);
  const [userInput, setUserInput] = React.useState("");
  const [running, setRunning] = React.useState(false);
  const [response, setResponse] = React.useState<AssistantResponse | null>(null);
  const [error, setError] = React.useState("");

  React.useEffect(() => {
    Promise.all([api.listDocuments(), api.getSettings()])
      .then(([dRes, sRes]) => {
        const indexed = dRes.documents.filter((d) => d.is_indexed);
        setDocs(indexed);
        setSettings(sRes);
        setModelName(sRes.active_model);
        if (indexed.length > 0) {
          setSelectedDocIds([indexed[0].id]);
        } else {
          setUseRag(false);
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load assistant"));
  }, []);

  const toggleDoc = (id: number) => {
    setSelectedDocIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const handleRun = async () => {
    if (!userInput.trim()) {
      toast.warning("Enter a concept, paragraph, equation, or prompt.");
      return;
    }
    setRunning(true);
    setError("");
    try {
      const res = await api.runAssistant({
        mode,
        user_input: userInput,
        document_ids: useRag && selectedDocIds.length > 0 ? selectedDocIds : undefined,
        model_name: modelName,
      });
      setResponse(res.response);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Assistant request failed");
    } finally {
      setRunning(false);
    }
  };

  const fullMarkdown = response
    ? `# ${response.mode}\n\n**Query:** ${response.query}\n\n` +
      (response.document_grounded_answer
        ? `## Document-Grounded Analysis\n${response.document_grounded_answer}\n\n`
        : "") +
      (response.general_ai_explanation
        ? `## General AI Knowledge & Explanation\n${response.general_ai_explanation}\n`
        : "")
    : "";

  return (
    <PageContainer
      title="AI Research Assistant"
      description="10 specialized academic workflows with optional FAISS RAG grounding and transparent separation between paper facts and general AI knowledge."
    >
      {error ? <ErrorBanner message={error} /> : null}

      <Card>
        <CardContent className="space-y-4 p-5">
          <div className="grid gap-4 md:grid-cols-3">
            <div className="md:col-span-2 space-y-1.5">
              <label className="text-xs font-medium text-[var(--muted-foreground)]">
                Assistant Capability
              </label>
              <Select value={mode} onChange={(e) => setMode(e.target.value)}>
                {(settings?.assistant_modes || DEFAULT_MODES).map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </Select>
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-[var(--muted-foreground)]">AI Model</label>
              <Select value={modelName} onChange={(e) => setModelName(e.target.value)}>
                {(settings?.models || []).map((m) => (
                  <option key={m.display_name} value={m.display_name}>
                    {m.display_name}
                  </option>
                ))}
              </Select>
            </div>
          </div>

          <label className="flex cursor-pointer items-center gap-2.5 text-sm">
            <input
              type="checkbox"
              checked={useRag}
              disabled={docs.length === 0}
              onChange={(e) => setUseRag(e.target.checked)}
              className="h-4 w-4 accent-violet-600"
            />
            <span>
              Ground answer in uploaded research papers via FAISS RAG{" "}
              {docs.length === 0 ? "(upload & index a PDF first)" : ""}
            </span>
          </label>

          {useRag && docs.length > 0 ? (
            <div className="flex flex-wrap gap-2">
              {docs.map((d) => {
                const active = selectedDocIds.includes(d.id);
                return (
                  <button
                    key={d.id}
                    type="button"
                    onClick={() => toggleDoc(d.id)}
                    className={cn(
                      "rounded-full border px-3 py-1 text-xs transition-colors cursor-pointer",
                      active
                        ? "border-violet-500 bg-violet-500/15 text-violet-700 dark:text-violet-300"
                        : "border-[var(--border)] text-[var(--muted-foreground)]"
                    )}
                  >
                    {d.title.slice(0, 40)}
                  </button>
                );
              })}
            </div>
          ) : null}

          <div className="space-y-1.5">
            <label className="text-xs font-medium text-[var(--muted-foreground)]">
              Topic, Research Question, Complex Paragraph, or Equation
            </label>
            <Textarea
              value={userInput}
              onChange={(e) => setUserInput(e.target.value)}
              placeholder="Paste a paragraph to simplify, an equation to explain, or request viva questions / MCQs / presentation slides..."
              className="min-h-[130px]"
            />
          </div>

          <div className="flex justify-end">
            <Button onClick={handleRun} loading={running}>
              <Sparkles className="h-4 w-4" />
              Run Assistant
            </Button>
          </div>
        </CardContent>
      </Card>

      {response ? (
        <div className="space-y-4">
          <FallbackNotice usedFallback={response.used_fallback} note={response.fallback_note} />

          <div className="flex justify-end gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                navigator.clipboard.writeText(fullMarkdown);
                toast.success("Copied to clipboard.");
              }}
            >
              <Copy className="h-3.5 w-3.5" />
              Copy
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() =>
                downloadTextFile(fullMarkdown, "research_assistant.md", "text/markdown")
              }
            >
              <Download className="h-3.5 w-3.5" />
              Download MD
            </Button>
          </div>

          {response.document_grounded_answer ? (
            <Card className="border-emerald-500/30">
              <CardHeader>
                <Badge variant="green" className="w-fit mb-1">
                  Document-Grounded Analysis (From Uploaded Papers)
                </Badge>
                <CardTitle>{response.mode}</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="whitespace-pre-wrap text-sm leading-relaxed">
                  {response.document_grounded_answer}
                </div>
              </CardContent>
            </Card>
          ) : null}

          {response.general_ai_explanation ? (
            <Card className="border-violet-500/30">
              <CardHeader>
                <Badge variant="purple" className="w-fit mb-1">
                  General AI Knowledge & Conceptual Explanation
                </Badge>
                <CardTitle>Background & Pedagogical Explanation</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="whitespace-pre-wrap text-sm leading-relaxed text-[var(--muted-foreground)]">
                  {response.general_ai_explanation}
                </div>
              </CardContent>
            </Card>
          ) : null}

          {response.citations.length > 0 ? (
            <Card>
              <CardHeader>
                <CardTitle>Supporting Paper Excerpts</CardTitle>
              </CardHeader>
              <CardContent className="grid gap-2.5 sm:grid-cols-2">
                {response.citations.map((c, idx) => (
                  <div
                    key={idx}
                    className="rounded-lg border border-[var(--border)] bg-[var(--background)]/60 p-3 text-xs space-y-1"
                  >
                    <div className="flex items-center justify-between">
                      <span className="flex items-center gap-1 font-medium truncate">
                        <FileText className="h-3.5 w-3.5 text-cyan-500" />
                        {c.filename}
                      </span>
                      <Badge variant="cyan">p. {c.page_number}</Badge>
                    </div>
                    <p className="line-clamp-3 text-[var(--muted-foreground)]">{c.excerpt}</p>
                  </div>
                ))}
              </CardContent>
            </Card>
          ) : null}
        </div>
      ) : null}
    </PageContainer>
  );
}

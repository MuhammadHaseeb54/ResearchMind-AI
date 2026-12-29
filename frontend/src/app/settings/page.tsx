"use client";

import * as React from "react";
import { useTheme } from "next-themes";
import {
  CheckCircle2,
  Database,
  KeyRound,
  RefreshCw,
  Save,
} from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import type { AppSettingsResponse } from "@/lib/types";
import { THEME_OPTIONS } from "@/components/layout/app-shell";
import { cn } from "@/lib/utils";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  ErrorBanner,
  Input,
  PageContainer,
  Select,
} from "@/components/ui/primitives";

export default function SettingsPage() {
  const { theme, setTheme } = useTheme();
  const [settings, setSettings] = React.useState<AppSettingsResponse | null>(null);
  const [hfToken, setHfToken] = React.useState("");
  const [activeModel, setActiveModel] = React.useState("Zephyr-7B");
  const [temperature, setTemperature] = React.useState(0.3);
  const [maxTokens, setMaxTokens] = React.useState(1024);
  const [embeddingModel, setEmbeddingModel] = React.useState("sentence-transformers/all-MiniLM-L6-v2");
  const [chunkSize, setChunkSize] = React.useState(1000);
  const [chunkOverlap, setChunkOverlap] = React.useState(200);
  const [topK, setTopK] = React.useState(5);
  const [minSim, setMinSim] = React.useState(0.18);
  const [saving, setSaving] = React.useState(false);
  const [rebuilding, setRebuilding] = React.useState(false);
  const [error, setError] = React.useState("");

  const load = React.useCallback(async () => {
    setError("");
    try {
      const res = await api.getSettings();
      setSettings(res);
      setActiveModel(res.active_model);
      setTemperature(res.temperature);
      setMaxTokens(res.max_new_tokens);
      setEmbeddingModel(res.embedding_model);
      setChunkSize(res.chunk_size);
      setChunkOverlap(res.chunk_overlap);
      setTopK(res.rag_top_k);
      setMinSim(res.rag_min_similarity);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load settings");
    }
  }, []);

  React.useEffect(() => {
    load();
  }, [load]);

  const handleSave = async () => {
    if (chunkOverlap >= chunkSize) {
      toast.error("Chunk overlap must be smaller than chunk size.");
      return;
    }
    setSaving(true);
    try {
      const updated = await api.updateSettings({
        ...(hfToken.trim() ? { hf_api_token: hfToken.trim() } : {}),
        active_model: activeModel,
        temperature,
        max_new_tokens: maxTokens,
        embedding_model: embeddingModel,
        chunk_size: chunkSize,
        chunk_overlap: chunkOverlap,
        rag_top_k: topK,
        rag_min_similarity: minSim,
      });
      setSettings(updated);
      setHfToken("");
      toast.success("Settings saved to live Python AI backend.");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to save settings");
    } finally {
      setSaving(false);
    }
  };

  const handleRebuildIndex = async () => {
    setRebuilding(true);
    try {
      const res = await api.reindexAllDocuments();
      toast.success(`Rebuilt FAISS index (${res.total_chunks_indexed} total chunks).`);
      load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "FAISS rebuild failed");
    } finally {
      setRebuilding(false);
    }
  };

  return (
    <PageContainer
      title="Platform Settings"
      description="Configure HuggingFace API authentication, default LLM models, FAISS RAG parameters, appearance theme, and inspect backend diagnostics."
      actions={
        <Button onClick={handleSave} loading={saving}>
          <Save className="h-4 w-4" />
          Save Configuration
        </Button>
      }
    >
      {error ? <ErrorBanner message={error} onRetry={load} /> : null}

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Theme & Appearance — 4 Curated Modes */}
        <Card>
          <CardHeader>
            <CardTitle>Appearance & Color Modes</CardTitle>
            <CardDescription>
              Choose from 4 vibrant, persistent ResearchMind AI workspace themes
            </CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-2.5">
            {THEME_OPTIONS.map((opt) => {
              const Icon = opt.icon;
              const active = theme === opt.id;
              return (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setTheme(opt.id)}
                  className={cn(
                    "flex items-center gap-2.5 rounded-xl border p-3 text-left text-xs font-medium transition-all cursor-pointer",
                    active
                      ? "border-violet-500 bg-violet-500/15 text-[var(--foreground)] shadow-sm"
                      : "border-[var(--border)] bg-[var(--background)]/50 text-[var(--muted-foreground)] hover:border-violet-500/40"
                  )}
                >
                  <span
                    className={cn(
                      "flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br text-white shadow-xs",
                      opt.swatch
                    )}
                  >
                    <Icon className="h-3.5 w-3.5" />
                  </span>
                  <span className="truncate">{opt.label}</span>
                </button>
              );
            })}
          </CardContent>
        </Card>

        {/* HuggingFace API Auth */}
        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <div>
              <CardTitle className="flex items-center gap-2">
                <KeyRound className="h-4 w-4 text-violet-500" />
                HuggingFace API Token
              </CardTitle>
              <CardDescription>
                Stored in backend runtime memory only (never logged or returned to UI)
              </CardDescription>
            </div>
            <Badge variant={settings?.has_hf_token ? "green" : "amber"}>
              {settings?.has_hf_token ? "Connected" : "Not Set"}
            </Badge>
          </CardHeader>
          <CardContent className="space-y-2">
            <Input
              type="password"
              value={hfToken}
              onChange={(e) => setHfToken(e.target.value)}
              placeholder="hf_... (leave blank to keep existing .env / session token)"
            />
            <p className="text-[11px] text-[var(--muted-foreground)]">
              For permanent configuration across restarts, place{" "}
              <code className="font-mono">HUGGINGFACEHUB_API_TOKEN=...</code> in root{" "}
              <code className="font-mono">.env</code>.
            </p>
          </CardContent>
        </Card>

        {/* LLM Settings */}
        <Card>
          <CardHeader>
            <CardTitle>LLM Model & Generation</CardTitle>
            <CardDescription>Preserves original Zephyr-7B, Flan-T5, Mistral-7B + modern models</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-[var(--muted-foreground)]">
                Default Model
              </label>
              <Select value={activeModel} onChange={(e) => setActiveModel(e.target.value)}>
                {(settings?.models || []).map((m) => (
                  <option key={m.display_name} value={m.display_name}>
                    {m.display_name} — {m.repo_id}
                  </option>
                ))}
              </Select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-[var(--muted-foreground)]">
                  Temperature ({temperature})
                </label>
                <Input
                  type="number"
                  step={0.05}
                  min={0.05}
                  max={1}
                  value={temperature}
                  onChange={(e) => setTemperature(Number(e.target.value))}
                />
              </div>
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-[var(--muted-foreground)]">
                  Max New Tokens
                </label>
                <Input
                  type="number"
                  step={64}
                  min={128}
                  max={4096}
                  value={maxTokens}
                  onChange={(e) => setMaxTokens(Number(e.target.value))}
                />
              </div>
            </div>
          </CardContent>
        </Card>

        {/* RAG & Embeddings */}
        <Card>
          <CardHeader>
            <CardTitle>Chunking, Embeddings & FAISS Retrieval</CardTitle>
            <CardDescription>Tune semantic retrieval granularity and rebuild FAISS</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-[var(--muted-foreground)]">
                Embedding Model
              </label>
              <Select
                value={embeddingModel}
                onChange={(e) => setEmbeddingModel(e.target.value)}
              >
                {Object.entries(settings?.embedding_models || {}).map(([lbl, repo]) => (
                  <option key={repo} value={repo}>
                    {lbl}
                  </option>
                ))}
              </Select>
            </div>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="space-y-1">
                <label className="text-[11px] text-[var(--muted-foreground)]">Chunk Size</label>
                <Input
                  type="number"
                  value={chunkSize}
                  onChange={(e) => setChunkSize(Number(e.target.value))}
                />
              </div>
              <div className="space-y-1">
                <label className="text-[11px] text-[var(--muted-foreground)]">Overlap</label>
                <Input
                  type="number"
                  value={chunkOverlap}
                  onChange={(e) => setChunkOverlap(Number(e.target.value))}
                />
              </div>
              <div className="space-y-1">
                <label className="text-[11px] text-[var(--muted-foreground)]">Top-K</label>
                <Input
                  type="number"
                  value={topK}
                  onChange={(e) => setTopK(Number(e.target.value))}
                />
              </div>
              <div className="space-y-1">
                <label className="text-[11px] text-[var(--muted-foreground)]">Min Sim</label>
                <Input
                  type="number"
                  step={0.02}
                  value={minSim}
                  onChange={(e) => setMinSim(Number(e.target.value))}
                />
              </div>
            </div>
            <Button variant="outline" size="sm" onClick={handleRebuildIndex} loading={rebuilding}>
              <RefreshCw className="h-3.5 w-3.5" />
              Rebuild FAISS Index for All Papers
            </Button>
          </CardContent>
        </Card>
      </div>

      {/* Backend Diagnostics */}
      {settings ? (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Database className="h-4 w-4 text-cyan-500" />
              Backend Runtime Diagnostics
            </CardTitle>
          </CardHeader>
          <CardContent className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4 text-xs">
            <div className="rounded-lg border border-[var(--border)] bg-[var(--background)]/60 p-3">
              <span className="text-[var(--muted-foreground)]">Embedding Backend</span>
              <p className="mt-1 font-mono font-medium">{settings.embedding_backend}</p>
            </div>
            <div className="rounded-lg border border-[var(--border)] bg-[var(--background)]/60 p-3">
              <span className="text-[var(--muted-foreground)]">FAISS Index</span>
              <p className="mt-1 font-mono font-medium">
                {settings.vector_stats.total_chunks} vectors ({settings.vector_stats.dimension}d)
              </p>
            </div>
            <div className="rounded-lg border border-[var(--border)] bg-[var(--background)]/60 p-3">
              <span className="text-[var(--muted-foreground)]">OCR Engine</span>
              <p className="mt-1 font-mono font-medium">{settings.ocr_backend}</p>
            </div>
            <div className="rounded-lg border border-[var(--border)] bg-[var(--background)]/60 p-3">
              <span className="text-[var(--muted-foreground)]">Database</span>
              <p className="mt-1 flex items-center gap-1 font-mono font-medium">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                {settings.database_url}
              </p>
            </div>
          </CardContent>
        </Card>
      ) : null}
    </PageContainer>
  );
}

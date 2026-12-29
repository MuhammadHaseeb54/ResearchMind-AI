"use client";

import * as React from "react";
import Link from "next/link";
import { Download, Sparkles, Table2 } from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import type {
  AppSettingsResponse,
  ExtractedPaperInfo,
  ResearchDocument,
} from "@/lib/types";
import { downloadTextFile } from "@/lib/utils";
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

export default function ExtractionPage() {
  const [docs, setDocs] = React.useState<ResearchDocument[]>([]);
  const [settings, setSettings] = React.useState<AppSettingsResponse | null>(null);
  const [selectedDocId, setSelectedDocId] = React.useState("");
  const [modelName, setModelName] = React.useState("Zephyr-7B");
  const [running, setRunning] = React.useState(false);
  const [info, setInfo] = React.useState<ExtractedPaperInfo | null>(null);
  const [error, setError] = React.useState("");

  React.useEffect(() => {
    Promise.all([api.listDocuments(), api.getSettings()])
      .then(([dRes, sRes]) => {
        setDocs(dRes.documents);
        setSettings(sRes);
        setModelName(sRes.active_model);
        if (dRes.documents.length > 0) {
          const docParam =
            typeof window !== "undefined"
              ? new URLSearchParams(window.location.search).get("doc")
              : null;
          const matched = docParam
            ? dRes.documents.find((d) => String(d.id) === docParam)
            : null;
          setSelectedDocId(String(matched ? matched.id : dRes.documents[0].id));
        }
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load papers"));
  }, []);

  const handleExtract = async () => {
    if (!selectedDocId) return;
    setRunning(true);
    setError("");
    try {
      const res = await api.extractInfo(Number(selectedDocId), modelName);
      setInfo(res.extraction);
      toast.success("Structured research metadata extracted.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Extraction failed");
    } finally {
      setRunning(false);
    }
  };

  const exportCsv = () => {
    if (!info) return;
    const rows = [
      ["Paper Title", info.paper_title],
      ["Authors", info.authors.join("; ")],
      ["Publication Year", info.publication_year],
      ["Keywords", info.keywords.join("; ")],
      ["Datasets", info.dataset_names.join("; ")],
      [
        "Dataset Sizes",
        Object.entries(info.dataset_sizes)
          .map(([k, v]) => `${k}: ${v}`)
          .join("; "),
      ],
      ["Algorithms", info.algorithms.join("; ")],
      ["Model Architectures", info.model_architectures.join("; ")],
      ["Evaluation Metrics", info.evaluation_metrics.join("; ")],
      ["Methodology", info.methodology],
    ];
    const csv =
      "Field,Value\n" +
      rows.map(([k, v]) => `"${k}","${(v || "").replace(/"/g, '""')}"`).join("\n");
    downloadTextFile(csv, "extracted_paper_info.csv", "text/csv");
  };

  if (docs.length === 0 && !error) {
    return (
      <PageContainer
        title="Structured Information Extraction"
        description="Extract 16 verified academic metadata, dataset, architecture, metric, result, and reference fields without fabricating missing values."
      >
        <EmptyState
          icon={<Table2 className="h-6 w-6" />}
          title="No research papers available"
          description="Upload a PDF research paper first to run structured information extraction."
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
      title="Structured Information Extraction"
      description="Extract bibliographic metadata, datasets, dataset sizes, algorithms, architectures, evaluation metrics, experimental results, and references."
    >
      {error ? <ErrorBanner message={error} /> : null}

      <Card>
        <CardContent className="grid gap-4 p-5 md:grid-cols-4">
          <div className="md:col-span-2 space-y-1.5">
            <label className="text-xs font-medium text-[var(--muted-foreground)]">
              Select Research Paper
            </label>
            <Select value={selectedDocId} onChange={(e) => setSelectedDocId(e.target.value)}>
              {docs.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.title} ({d.page_count}p)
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
          <div className="flex items-end">
            <Button onClick={handleExtract} loading={running} className="w-full">
              <Sparkles className="h-4 w-4" />
              Extract Fields
            </Button>
          </div>
        </CardContent>
      </Card>

      {info ? (
        <div className="space-y-5">
          <FallbackNotice usedFallback={info.used_fallback} note={info.fallback_note} />

          <div className="flex justify-end gap-2">
            <Button variant="outline" size="sm" onClick={exportCsv}>
              <Download className="h-3.5 w-3.5" />
              Export CSV
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() =>
                downloadTextFile(
                  JSON.stringify(info, null, 2),
                  "extracted_paper_info.json",
                  "application/json"
                )
              }
            >
              <Download className="h-3.5 w-3.5" />
              Export JSON
            </Button>
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Bibliographic Metadata</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                <div>
                  <span className="text-xs text-[var(--muted-foreground)]">Title</span>
                  <p className="font-medium">{info.paper_title}</p>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <span className="text-xs text-[var(--muted-foreground)]">Authors</span>
                    <p>{info.authors.join(", ") || "Not specified in document"}</p>
                  </div>
                  <div>
                    <span className="text-xs text-[var(--muted-foreground)]">Year</span>
                    <p>{info.publication_year}</p>
                  </div>
                </div>
                <div>
                  <span className="text-xs text-[var(--muted-foreground)]">Keywords</span>
                  <div className="mt-1 flex flex-wrap gap-1.5">
                    {info.keywords.length > 0 ? (
                      info.keywords.map((k, i) => (
                        <Badge key={i} variant="purple">
                          {k}
                        </Badge>
                      ))
                    ) : (
                      <span className="text-xs text-[var(--muted-foreground)]">Not specified</span>
                    )}
                  </div>
                </div>
                <div>
                  <span className="text-xs text-[var(--muted-foreground)]">Abstract</span>
                  <p className="mt-1 text-xs leading-relaxed text-[var(--muted-foreground)]">
                    {info.abstract}
                  </p>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Technical Components & Datasets</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                {[
                  { label: "Datasets", items: info.dataset_names, variant: "cyan" as const },
                  { label: "Algorithms", items: info.algorithms, variant: "purple" as const },
                  { label: "Model Architectures", items: info.model_architectures, variant: "purple" as const },
                  { label: "Evaluation Metrics", items: info.evaluation_metrics, variant: "green" as const },
                ].map((row) => (
                  <div key={row.label}>
                    <span className="font-medium text-[var(--muted-foreground)]">{row.label}</span>
                    <div className="mt-1 flex flex-wrap gap-1.5">
                      {row.items.length > 0 ? (
                        row.items.map((x, i) => (
                          <Badge key={i} variant={row.variant}>
                            {x}
                          </Badge>
                        ))
                      ) : (
                        <span className="text-[var(--muted-foreground)]">Not specified in document</span>
                      )}
                    </div>
                  </div>
                ))}

                <div>
                  <span className="font-medium text-[var(--muted-foreground)]">Dataset Sizes</span>
                  {Object.keys(info.dataset_sizes).length > 0 ? (
                    <div className="mt-1 space-y-1">
                      {Object.entries(info.dataset_sizes).map(([ds, sz]) => (
                        <div key={ds} className="flex justify-between rounded-md bg-[var(--background)] px-2.5 py-1.5">
                          <span className="font-medium">{ds}</span>
                          <span className="text-[var(--muted-foreground)]">{sz}</span>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="mt-1 text-[var(--muted-foreground)]">Not specified in document</p>
                  )}
                </div>
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Objectives & Methodology</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-sm text-[var(--muted-foreground)]">
                <ul className="list-disc space-y-1 pl-4">
                  {(info.research_objectives.length > 0
                    ? info.research_objectives
                    : ["Not specified in document"]
                  ).map((o, i) => (
                    <li key={i}>{o}</li>
                  ))}
                </ul>
                <p className="border-t border-[var(--border)] pt-3 text-xs leading-relaxed">
                  {info.methodology}
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Results, Limitations & Future Work</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-xs text-[var(--muted-foreground)]">
                <div>
                  <Badge variant="green" className="mb-1">
                    Experimental Results
                  </Badge>
                  <ul className="list-disc space-y-1 pl-4">
                    {(info.experimental_results.length > 0
                      ? info.experimental_results
                      : ["Not specified in document"]
                    ).map((r, i) => (
                      <li key={i}>{r}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <Badge variant="amber" className="mb-1">
                    Limitations
                  </Badge>
                  <ul className="list-disc space-y-1 pl-4">
                    {(info.limitations.length > 0
                      ? info.limitations
                      : ["Not specified in document"]
                    ).map((l, i) => (
                      <li key={i}>{l}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <Badge variant="cyan" className="mb-1">
                    Future Work
                  </Badge>
                  <ul className="list-disc space-y-1 pl-4">
                    {(info.future_work.length > 0
                      ? info.future_work
                      : ["Not specified in document"]
                    ).map((f, i) => (
                      <li key={i}>{f}</li>
                    ))}
                  </ul>
                </div>
              </CardContent>
            </Card>
          </div>

          {info.references.length > 0 ? (
            <Card>
              <CardHeader>
                <CardTitle>Extracted References ({info.references.length})</CardTitle>
              </CardHeader>
              <CardContent>
                <ol className="list-decimal space-y-1.5 pl-5 text-xs text-[var(--muted-foreground)]">
                  {info.references.map((ref, i) => (
                    <li key={i}>{ref}</li>
                  ))}
                </ol>
              </CardContent>
            </Card>
          ) : null}
        </div>
      ) : null}
    </PageContainer>
  );
}

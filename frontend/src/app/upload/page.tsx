"use client";

import * as React from "react";
import Link from "next/link";
import {
  CheckCircle2,
  Eye,
  FileText,
  FileUp,
  Layers,
  ScanText,
  Trash2,
  UploadCloud,
  XCircle,
} from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import type { DocumentPage, ResearchDocument } from "@/lib/types";
import { cn, formatBytes } from "@/lib/utils";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  ErrorBanner,
  PageContainer,
} from "@/components/ui/primitives";

const MAX_MB = 25;

export default function UploadPage() {
  const [stagedFiles, setStagedFiles] = React.useState<File[]>([]);
  const [dragging, setDragging] = React.useState(false);
  const [enableOcr, setEnableOcr] = React.useState(true);
  const [autoIndex, setAutoIndex] = React.useState(true);
  const [uploading, setUploading] = React.useState(false);
  const [progress, setProgress] = React.useState(0);
  const [error, setError] = React.useState("");
  const [results, setResults] = React.useState<
    {
      filename: string;
      success: boolean;
      is_duplicate: boolean;
      ocr_pages_processed: number;
      chunks_indexed: number;
      error: string;
      message: string;
      document: ResearchDocument | null;
    }[]
  >([]);

  const [previewDoc, setPreviewDoc] = React.useState<ResearchDocument | null>(null);
  const [previewPages, setPreviewPages] = React.useState<DocumentPage[]>([]);
  const [previewPageNum, setPreviewPageNum] = React.useState(1);
  const [previewTab, setPreviewTab] = React.useState<"image" | "text" | "sections">("image");
  const fileInputRef = React.useRef<HTMLInputElement>(null);

  const stageFiles = (incoming: FileList | File[]) => {
    const valid: File[] = [];
    Array.from(incoming).forEach((f) => {
      if (!f.name.toLowerCase().endsWith(".pdf")) {
        toast.error(`Skipped "${f.name}" — only PDF files are supported.`);
        return;
      }
      if (f.size === 0) {
        toast.error(`Skipped "${f.name}" — file is empty.`);
        return;
      }
      if (f.size > MAX_MB * 1024 * 1024) {
        toast.error(`Skipped "${f.name}" — exceeds ${MAX_MB} MB limit.`);
        return;
      }
      valid.push(f);
    });
    if (valid.length > 0) {
      setStagedFiles((prev) => {
        const names = new Set(prev.map((p) => `${p.name}:${p.size}`));
        return [...prev, ...valid.filter((v) => !names.has(`${v.name}:${v.size}`))];
      });
    }
  };

  const handleUpload = async () => {
    if (stagedFiles.length === 0) return;
    setUploading(true);
    setError("");
    setProgress(20);
    const timer = window.setInterval(() => {
      setProgress((p) => (p < 88 ? p + 8 : p));
    }, 350);

    try {
      const res = await api.uploadDocuments(stagedFiles, enableOcr, autoIndex);
      setProgress(100);
      setResults(res.results);
      const okCount = res.results.filter((r) => r.success).length;
      if (okCount > 0) {
        toast.success(`Processed ${okCount} PDF paper(s).`);
        const firstDoc = res.results.find((r) => r.document)?.document || null;
        if (firstDoc) {
          await openPreview(firstDoc.id);
        }
      }
      setStagedFiles([]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      window.clearInterval(timer);
      setUploading(false);
      setTimeout(() => setProgress(0), 1200);
    }
  };

  const openPreview = async (docId: number) => {
    try {
      const detail = await api.getDocument(docId);
      setPreviewDoc(detail.document);
      setPreviewPages(detail.pages);
      setPreviewPageNum(1);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to load document preview");
    }
  };

  const activePage = previewPages.find((p) => p.page_number === previewPageNum);

  return (
    <PageContainer
      title="Upload Research Papers"
      description="Drag and drop one or multiple academic PDFs. Files are validated, SHA-256 deduplicated, parsed page-by-page with optional OCR, and indexed into FAISS."
      actions={
        <Link href="/library">
          <Button variant="outline" size="sm">
            Open Research Library
          </Button>
        </Link>
      }
    >
      {error ? <ErrorBanner message={error} /> : null}

      <div className="grid gap-6 lg:grid-cols-5">
        {/* Upload Dropzone & Queue */}
        <div className="space-y-4 lg:col-span-3">
          <Card>
            <CardContent className="p-6">
              <div
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragging(true);
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDragging(false);
                  stageFiles(e.dataTransfer.files);
                }}
                onClick={() => fileInputRef.current?.click()}
                className={cn(
                  "flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-12 text-center transition-all",
                  dragging
                    ? "border-violet-500 bg-violet-500/10"
                    : "border-[var(--border)] bg-[var(--background)]/50 hover:border-violet-500/50 hover:bg-violet-500/5"
                )}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="application/pdf,.pdf"
                  multiple
                  className="hidden"
                  onChange={(e) => {
                    if (e.target.files) stageFiles(e.target.files);
                    e.target.value = "";
                  }}
                />
                <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-xl bg-gradient-to-br from-violet-600/20 to-cyan-500/20 text-violet-600 dark:text-cyan-400">
                  <UploadCloud className="h-6 w-6" />
                </div>
                <p className="text-sm font-semibold">
                  Drag & drop academic PDF files here, or click to browse
                </p>
                <p className="mt-1 text-xs text-[var(--muted-foreground)]">
                  Supports multiple PDFs up to {MAX_MB} MB each · Automatic duplicate detection via SHA-256
                </p>
              </div>

              {/* Processing Options */}
              <div className="mt-5 grid gap-3 sm:grid-cols-2">
                <label className="flex cursor-pointer items-center justify-between rounded-lg border border-[var(--border)] bg-[var(--background)]/60 px-3.5 py-2.5 text-sm">
                  <span className="flex items-center gap-2">
                    <ScanText className="h-4 w-4 text-cyan-500" />
                    <span>OCR for scanned pages</span>
                  </span>
                  <input
                    type="checkbox"
                    checked={enableOcr}
                    onChange={(e) => setEnableOcr(e.target.checked)}
                    className="h-4 w-4 accent-violet-600"
                  />
                </label>

                <label className="flex cursor-pointer items-center justify-between rounded-lg border border-[var(--border)] bg-[var(--background)]/60 px-3.5 py-2.5 text-sm">
                  <span className="flex items-center gap-2">
                    <Layers className="h-4 w-4 text-violet-500" />
                    <span>Auto-index into FAISS</span>
                  </span>
                  <input
                    type="checkbox"
                    checked={autoIndex}
                    onChange={(e) => setAutoIndex(e.target.checked)}
                    className="h-4 w-4 accent-violet-600"
                  />
                </label>
              </div>

              {/* Staged Files */}
              {stagedFiles.length > 0 ? (
                <div className="mt-5 space-y-2.5">
                  <div className="flex items-center justify-between text-xs text-[var(--muted-foreground)]">
                    <span>{stagedFiles.length} PDF(s) ready to process</span>
                    <button
                      type="button"
                      onClick={() => setStagedFiles([])}
                      className="text-red-500 hover:underline cursor-pointer"
                    >
                      Clear queue
                    </button>
                  </div>
                  {stagedFiles.map((f, idx) => (
                    <div
                      key={`${f.name}-${idx}`}
                      className="flex items-center justify-between rounded-lg border border-[var(--border)] bg-[var(--background)]/60 px-3 py-2 text-sm"
                    >
                      <div className="flex items-center gap-2.5 min-w-0">
                        <FileText className="h-4 w-4 shrink-0 text-violet-500" />
                        <span className="truncate font-medium">{f.name}</span>
                        <Badge>{formatBytes(f.size)}</Badge>
                      </div>
                      <button
                        type="button"
                        onClick={() =>
                          setStagedFiles((prev) => prev.filter((_, i) => i !== idx))
                        }
                        className="rounded-md p-1 text-[var(--muted-foreground)] hover:text-red-500"
                        aria-label={`Remove ${f.name}`}
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  ))}

                  {uploading || progress > 0 ? (
                    <div className="space-y-1.5 pt-2">
                      <div className="flex justify-between text-xs text-[var(--muted-foreground)]">
                        <span>Extracting pages, OCR & generating FAISS embeddings…</span>
                        <span>{progress}%</span>
                      </div>
                      <div className="h-2 w-full overflow-hidden rounded-full bg-[var(--secondary)]">
                        <div
                          className="h-full bg-gradient-to-r from-violet-600 to-cyan-500 transition-all duration-300"
                          style={{ width: `${progress}%` }}
                        />
                      </div>
                    </div>
                  ) : null}

                  <div className="pt-2">
                    <Button
                      onClick={handleUpload}
                      loading={uploading}
                      className="w-full"
                      size="lg"
                    >
                      <FileUp className="h-4 w-4" />
                      Process & Index {stagedFiles.length} Paper(s)
                    </Button>
                  </div>
                </div>
              ) : null}
            </CardContent>
          </Card>

          {/* Processing Results */}
          {results.length > 0 ? (
            <Card>
              <CardHeader>
                <CardTitle>Ingestion Status</CardTitle>
                <CardDescription>Page extraction, deduplication, OCR, and FAISS indexing results</CardDescription>
              </CardHeader>
              <CardContent className="space-y-2.5">
                {results.map((r, i) => (
                  <div
                    key={`${r.filename}-${i}`}
                    className="flex flex-col gap-2 rounded-lg border border-[var(--border)] bg-[var(--background)]/60 p-3 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="flex items-start gap-2.5 min-w-0">
                      {r.success ? (
                        <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-500" />
                      ) : (
                        <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-500" />
                      )}
                      <div className="min-w-0">
                        <p className="truncate text-sm font-medium">{r.filename}</p>
                        <p className="text-xs text-[var(--muted-foreground)]">
                          {r.error || r.message}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      {r.is_duplicate ? <Badge variant="amber">Duplicate</Badge> : null}
                      {r.chunks_indexed > 0 ? (
                        <Badge variant="cyan">{r.chunks_indexed} chunks</Badge>
                      ) : null}
                      {r.document ? (
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => openPreview(r.document!.id)}
                        >
                          <Eye className="h-3.5 w-3.5" />
                          Preview
                        </Button>
                      ) : null}
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          ) : null}
        </div>

        {/* Live Document Preview Panel */}
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Document Preview</CardTitle>
            <CardDescription>
              {previewDoc
                ? `${previewDoc.title} (${previewDoc.page_count} pages)`
                : "Upload a PDF to inspect rendered pages, extracted text, and sections"}
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {previewDoc ? (
              <>
                <div className="flex flex-wrap gap-1.5">
                  <Badge variant="purple">{previewDoc.page_count} pages</Badge>
                  <Badge variant="cyan">{previewDoc.word_count.toLocaleString()} words</Badge>
                  <Badge variant="green">{previewDoc.chunk_count} FAISS chunks</Badge>
                  {previewDoc.ocr_pages_count > 0 ? (
                    <Badge variant="amber">{previewDoc.ocr_pages_count} OCR</Badge>
                  ) : null}
                </div>

                <div className="flex items-center justify-between gap-2">
                  <div className="flex rounded-lg border border-[var(--border)] p-0.5 text-xs">
                    {(["image", "text", "sections"] as const).map((t) => (
                      <button
                        key={t}
                        type="button"
                        onClick={() => setPreviewTab(t)}
                        className={cn(
                          "rounded-md px-2.5 py-1 capitalize cursor-pointer",
                          previewTab === t
                            ? "bg-[var(--primary)] text-white"
                            : "text-[var(--muted-foreground)]"
                        )}
                      >
                        {t}
                      </button>
                    ))}
                  </div>
                  {previewTab !== "sections" ? (
                    <div className="flex items-center gap-1.5 text-xs">
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={previewPageNum <= 1}
                        onClick={() => setPreviewPageNum((n) => Math.max(1, n - 1))}
                      >
                        Prev
                      </Button>
                      <span className="font-mono">
                        p. {previewPageNum}/{previewDoc.page_count}
                      </span>
                      <Button
                        variant="outline"
                        size="sm"
                        disabled={previewPageNum >= previewDoc.page_count}
                        onClick={() =>
                          setPreviewPageNum((n) => Math.min(previewDoc.page_count, n + 1))
                        }
                      >
                        Next
                      </Button>
                    </div>
                  ) : null}
                </div>

                {previewTab === "image" ? (
                  <div className="overflow-hidden rounded-lg border border-[var(--border)] bg-white">
                    <img
                      src={api.getPageImageUrl(previewDoc.id, previewPageNum)}
                      alt={`Page ${previewPageNum} preview of ${previewDoc.filename}`}
                      className="max-h-[480px] w-full object-contain"
                    />
                  </div>
                ) : null}

                {previewTab === "text" && activePage ? (
                  <div className="space-y-2">
                    <div className="flex items-center justify-between text-xs text-[var(--muted-foreground)]">
                      <span>Section: {activePage.section_heading || "Body"}</span>
                      <Badge variant={activePage.used_ocr ? "amber" : "green"}>
                        {activePage.used_ocr ? "OCR" : "Native text"}
                      </Badge>
                    </div>
                    <pre className="max-h-[440px] overflow-auto whitespace-pre-wrap rounded-lg border border-[var(--border)] bg-[var(--background)] p-3 font-mono text-xs leading-relaxed">
                      {activePage.text}
                    </pre>
                  </div>
                ) : null}

                {previewTab === "sections" ? (
                  <div className="max-h-[440px] space-y-2 overflow-auto">
                    {previewDoc.sections.length > 0 ? (
                      previewDoc.sections.map((s, idx) => (
                        <div
                          key={`${s.heading}-${idx}`}
                          className="flex items-center justify-between rounded-lg border border-[var(--border)] bg-[var(--background)]/60 px-3 py-2 text-xs"
                        >
                          <span className="font-medium">{s.heading}</span>
                          <Badge>
                            pp. {s.start_page}–{s.end_page}
                          </Badge>
                        </div>
                      ))
                    ) : (
                      <p className="text-xs text-[var(--muted-foreground)]">
                        No section headings detected.
                      </p>
                    )}
                  </div>
                ) : null}
              </>
            ) : (
              <div className="flex h-64 flex-col items-center justify-center rounded-xl border border-dashed border-[var(--border)] text-center text-xs text-[var(--muted-foreground)]">
                <FileText className="mb-2 h-8 w-8 opacity-40" />
                Rendered page image and extracted text will appear here after upload.
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </PageContainer>
  );
}

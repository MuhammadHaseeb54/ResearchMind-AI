"use client";

import * as React from "react";
import Link from "next/link";
import {
  BookOpen,
  Eye,
  FileText,
  LayoutGrid,
  List,
  MessageSquareText,
  RefreshCw,
  Search,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import type { DocumentPage, ResearchDocument } from "@/lib/types";
import { formatBytes, formatRelativeDate } from "@/lib/utils";
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  ConfirmDialog,
  EmptyState,
  ErrorBanner,
  Input,
  PageContainer,
  Select,
  Skeleton,
} from "@/components/ui/primitives";

export default function LibraryPage() {
  const [docs, setDocs] = React.useState<ResearchDocument[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState("");
  const [query, setQuery] = React.useState("");
  const [statusFilter, setStatusFilter] = React.useState<"all" | "indexed" | "ocr">("all");
  const [sortBy, setSortBy] = React.useState<"newest" | "title" | "pages">("newest");
  const [viewMode, setViewMode] = React.useState<"grid" | "list">("grid");
  const [reindexingAll, setReindexingAll] = React.useState(false);

  const [inspectDoc, setInspectDoc] = React.useState<ResearchDocument | null>(null);
  const [inspectPages, setInspectPages] = React.useState<DocumentPage[]>([]);
  const [inspectPageNum, setInspectPageNum] = React.useState(1);

  const [deleteTarget, setDeleteTarget] = React.useState<ResearchDocument | null>(null);
  const [deleting, setDeleting] = React.useState(false);

  const load = React.useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api.listDocuments();
      setDocs(res.documents);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load research library");
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    if (typeof window !== "undefined") {
      const qParam = new URLSearchParams(window.location.search).get("q");
      if (qParam) setQuery(qParam);
    }
    load();
  }, [load]);

  const filtered = React.useMemo(() => {
    let list = [...docs];
    if (query.trim()) {
      const q = query.trim().toLowerCase();
      list = list.filter(
        (d) =>
          d.title.toLowerCase().includes(q) ||
          d.authors.toLowerCase().includes(q) ||
          d.filename.toLowerCase().includes(q) ||
          d.keywords.toLowerCase().includes(q)
      );
    }
    if (statusFilter === "indexed") list = list.filter((d) => d.is_indexed);
    if (statusFilter === "ocr") list = list.filter((d) => d.ocr_pages_count > 0);
    if (sortBy === "title") list.sort((a, b) => a.title.localeCompare(b.title));
    if (sortBy === "pages") list.sort((a, b) => b.page_count - a.page_count);
    return list;
  }, [docs, query, statusFilter, sortBy]);

  const handleInspect = async (docId: number) => {
    try {
      const res = await api.getDocument(docId);
      setInspectDoc(res.document);
      setInspectPages(res.pages);
      setInspectPageNum(1);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to open paper");
    }
  };

  const handleReindexOne = async (doc: ResearchDocument) => {
    try {
      const res = await api.reindexDocument(doc.id);
      toast.success(`Indexed ${res.chunks_indexed} chunks for "${doc.title}".`);
      load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Re-index failed");
    }
  };

  const handleReindexAll = async () => {
    setReindexingAll(true);
    try {
      const res = await api.reindexAllDocuments();
      toast.success(`Re-indexed all papers (${res.total_chunks_indexed} total chunks).`);
      load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Re-index failed");
    } finally {
      setReindexingAll(false);
    }
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await api.deleteDocument(deleteTarget.id);
      toast.success(`Deleted "${deleteTarget.title}".`);
      if (inspectDoc?.id === deleteTarget.id) setInspectDoc(null);
      setDeleteTarget(null);
      load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Delete failed");
    } finally {
      setDeleting(false);
    }
  };

  return (
    <PageContainer
      title="Research Library"
      description="Search, filter, sort, preview, re-index, or delete all uploaded academic papers persisted in SQLite and FAISS."
      actions={
        <>
          <Button variant="outline" size="sm" onClick={handleReindexAll} loading={reindexingAll}>
            <RefreshCw className="h-3.5 w-3.5" />
            Re-index All
          </Button>
          <Link href="/upload">
            <Button size="sm">
              <UploadCloud className="h-3.5 w-3.5" />
              Upload Papers
            </Button>
          </Link>
        </>
      }
    >
      {error ? <ErrorBanner message={error} onRetry={load} /> : null}

      {/* Filter Toolbar */}
      <Card>
        <CardContent className="flex flex-col gap-3 p-4 md:flex-row md:items-center">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--muted-foreground)]" />
            <Input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search by title, author, filename, or keyword..."
              className="pl-9"
            />
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value as "all" | "indexed" | "ocr")}
              className="w-36"
              aria-label="Filter papers"
            >
              <option value="all">All Papers</option>
              <option value="indexed">FAISS Indexed</option>
              <option value="ocr">Used OCR</option>
            </Select>
            <Select
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as "newest" | "title" | "pages")}
              className="w-36"
              aria-label="Sort papers"
            >
              <option value="newest">Newest First</option>
              <option value="title">Title (A–Z)</option>
              <option value="pages">Most Pages</option>
            </Select>
            <div className="flex rounded-lg border border-[var(--border)] p-0.5">
              <button
                type="button"
                onClick={() => setViewMode("grid")}
                className={`rounded-md p-1.5 cursor-pointer ${
                  viewMode === "grid"
                    ? "bg-[var(--primary)] text-white"
                    : "text-[var(--muted-foreground)]"
                }`}
                aria-label="Grid view"
              >
                <LayoutGrid className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={() => setViewMode("list")}
                className={`rounded-md p-1.5 cursor-pointer ${
                  viewMode === "list"
                    ? "bg-[var(--primary)] text-white"
                    : "text-[var(--muted-foreground)]"
                }`}
                aria-label="List view"
              >
                <List className="h-4 w-4" />
              </button>
            </div>
          </div>
        </CardContent>
      </Card>

      {loading ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <Card key={i}>
              <CardContent className="p-5 space-y-3">
                <Skeleton className="h-5 w-3/4" />
                <Skeleton className="h-3 w-1/2" />
                <Skeleton className="h-16 w-full" />
              </CardContent>
            </Card>
          ))}
        </div>
      ) : filtered.length === 0 ? (
        <EmptyState
          icon={<BookOpen className="h-6 w-6" />}
          title="No matching research papers"
          description="Upload PDF research papers to populate your searchable library and FAISS vector index."
          action={
            <Link href="/upload">
              <Button>
                <UploadCloud className="h-4 w-4" />
                Upload PDF Papers
              </Button>
            </Link>
          }
        />
      ) : viewMode === "grid" ? (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {filtered.map((doc) => (
            <Card key={doc.id} className="flex flex-col justify-between transition-all hover:border-violet-500/40">
              <CardHeader>
                <div className="flex items-start justify-between gap-2">
                  <CardTitle className="line-clamp-2 text-base">{doc.title}</CardTitle>
                  <Badge variant={doc.is_indexed ? "green" : "amber"}>
                    {doc.is_indexed ? "Indexed" : "Parsed"}
                  </Badge>
                </div>
                <CardDescription className="line-clamp-1">
                  {doc.authors || doc.filename} {doc.publication_year ? `· ${doc.publication_year}` : ""}
                </CardDescription>
              </CardHeader>
              <CardContent className="space-y-4">
                <p className="line-clamp-3 text-xs text-[var(--muted-foreground)]">
                  {doc.abstract || "No abstract metadata extracted — open preview to read page text."}
                </p>
                <div className="flex flex-wrap gap-1.5">
                  <Badge variant="purple">{doc.page_count} pages</Badge>
                  <Badge variant="cyan">{doc.chunk_count} chunks</Badge>
                  <Badge>{formatBytes(doc.file_size_bytes)}</Badge>
                  {doc.ocr_pages_count > 0 ? <Badge variant="amber">{doc.ocr_pages_count} OCR</Badge> : null}
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border)] pt-3">
                  <span className="text-[11px] text-[var(--muted-foreground)]">
                    {formatRelativeDate(doc.created_at)}
                  </span>
                  <div className="flex items-center gap-1">
                    <Button variant="ghost" size="sm" onClick={() => handleInspect(doc.id)}>
                      <Eye className="h-3.5 w-3.5" />
                      Inspect
                    </Button>
                    <Link href={`/summarization?doc=${doc.id}`}>
                      <Button variant="ghost" size="icon" title="Summarize">
                        <FileText className="h-3.5 w-3.5" />
                      </Button>
                    </Link>
                    <Link href={`/chat?doc=${doc.id}`}>
                      <Button variant="ghost" size="icon" title="Chat with paper">
                        <MessageSquareText className="h-3.5 w-3.5" />
                      </Button>
                    </Link>
                    <Button
                      variant="ghost"
                      size="icon"
                      title="Re-index FAISS"
                      onClick={() => handleReindexOne(doc)}
                    >
                      <RefreshCw className="h-3.5 w-3.5" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      title="Delete paper"
                      onClick={() => setDeleteTarget(doc)}
                      className="text-red-500 hover:text-red-600"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-[var(--border)] bg-[var(--secondary)]/60 text-xs text-[var(--muted-foreground)]">
                <tr>
                  <th className="px-4 py-3 font-medium">Paper</th>
                  <th className="px-4 py-3 font-medium">Year</th>
                  <th className="px-4 py-3 font-medium">Pages / Chunks</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium">Uploaded</th>
                  <th className="px-4 py-3 text-right font-medium">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border)]">
                {filtered.map((doc) => (
                  <tr key={doc.id} className="hover:bg-[var(--secondary)]/30">
                    <td className="px-4 py-3">
                      <div className="font-medium max-w-md truncate">{doc.title}</div>
                      <div className="text-xs text-[var(--muted-foreground)] truncate max-w-md">
                        {doc.authors || doc.filename}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs">{doc.publication_year || "—"}</td>
                    <td className="px-4 py-3 text-xs font-mono">
                      {doc.page_count}p · {doc.chunk_count}c
                    </td>
                    <td className="px-4 py-3">
                      <Badge variant={doc.is_indexed ? "green" : "amber"}>
                        {doc.is_indexed ? "Indexed" : "Parsed"}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-xs text-[var(--muted-foreground)]">
                      {formatRelativeDate(doc.created_at)}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-1">
                        <Button variant="outline" size="sm" onClick={() => handleInspect(doc.id)}>
                          Inspect
                        </Button>
                        <Button
                          variant="ghost"
                          size="icon"
                          onClick={() => setDeleteTarget(doc)}
                          className="text-red-500"
                        >
                          <Trash2 className="h-4 w-4" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* Document Inspector */}
      {inspectDoc ? (
        <Card className="border-violet-500/40">
          <CardHeader className="flex-row items-start justify-between gap-4">
            <div>
              <CardTitle className="text-base">{inspectDoc.title}</CardTitle>
              <CardDescription>
                {inspectDoc.filename} · {inspectDoc.page_count} pages · {inspectDoc.word_count.toLocaleString()} words
              </CardDescription>
            </div>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={inspectPageNum <= 1}
                onClick={() => setInspectPageNum((n) => Math.max(1, n - 1))}
              >
                Prev
              </Button>
              <span className="font-mono text-xs">
                p. {inspectPageNum}/{inspectDoc.page_count}
              </span>
              <Button
                variant="outline"
                size="sm"
                disabled={inspectPageNum >= inspectDoc.page_count}
                onClick={() =>
                  setInspectPageNum((n) => Math.min(inspectDoc.page_count, n + 1))
                }
              >
                Next
              </Button>
              <Button variant="ghost" size="sm" onClick={() => setInspectDoc(null)}>
                Close
              </Button>
            </div>
          </CardHeader>
          <CardContent className="grid gap-4 lg:grid-cols-2">
            <div className="overflow-hidden rounded-lg border border-[var(--border)] bg-white">
              <img
                src={api.getPageImageUrl(inspectDoc.id, inspectPageNum)}
                alt={`Rendered page ${inspectPageNum}`}
                className="max-h-[460px] w-full object-contain"
              />
            </div>
            <pre className="max-h-[460px] overflow-auto whitespace-pre-wrap rounded-lg border border-[var(--border)] bg-[var(--background)] p-4 font-mono text-xs leading-relaxed">
              {inspectPages.find((p) => p.page_number === inspectPageNum)?.text || "No text on this page."}
            </pre>
          </CardContent>
        </Card>
      ) : null}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete research paper?"
        description={`This will permanently remove "${deleteTarget?.title}" from SQLite, delete its uploaded PDF, and rebuild the FAISS vector store.`}
        confirmLabel="Delete Paper"
        destructive
        loading={deleting}
        onConfirm={handleConfirmDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </PageContainer>
  );
}

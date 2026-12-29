"use client";

import * as React from "react";
import Link from "next/link";
import {
  BookOpen,
  Bot,
  FileText,
  Loader2,
  MessageSquarePlus,
  Send,
  Trash2,
  User,
} from "lucide-react";
import { toast } from "sonner";
import { api } from "@/lib/api";
import type {
  AppSettingsResponse,
  ChatMessage,
  ChatSession,
  ResearchDocument,
} from "@/lib/types";
import { cn } from "@/lib/utils";
import {
  Badge,
  Button,
  Card,
  CardContent,
  ConfirmDialog,
  EmptyState,
  ErrorBanner,
  FallbackNotice,
  Input,
  PageContainer,
  Select,
} from "@/components/ui/primitives";

const SUGGESTED_QUESTIONS = [
  "What is the main objective of this paper?",
  "Which methodology is used?",
  "What dataset was used?",
  "Explain the proposed algorithm.",
  "What are the major findings?",
  "What limitations are identified?",
  "What is the contribution of this paper?",
];

export default function ChatPage() {
  const [docs, setDocs] = React.useState<ResearchDocument[]>([]);
  const [settings, setSettings] = React.useState<AppSettingsResponse | null>(null);
  const [sessions, setSessions] = React.useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = React.useState<number | null>(null);
  const [messages, setMessages] = React.useState<ChatMessage[]>([]);
  const [selectedDocIds, setSelectedDocIds] = React.useState<number[]>([]);
  const [modelName, setModelName] = React.useState("Zephyr-7B");
  const [topK, setTopK] = React.useState(5);
  const [input, setInput] = React.useState("");
  const [sending, setSending] = React.useState(false);
  const [error, setError] = React.useState("");
  const [deleteSessId, setDeleteSessId] = React.useState<number | null>(null);
  const endRef = React.useRef<HTMLDivElement>(null);

  const loadInitial = React.useCallback(async () => {
    setError("");
    try {
      const [dRes, sRes, cRes] = await Promise.all([
        api.listDocuments(),
        api.getSettings(),
        api.listChatSessions(),
      ]);
      const indexed = dRes.documents.filter((d) => d.is_indexed);
      setDocs(indexed);
      setSettings(sRes);
      setModelName(sRes.active_model);
      setTopK(sRes.rag_top_k);
      setSessions(cRes.sessions);
      if (indexed.length > 0 && selectedDocIds.length === 0) {
        const docParam =
          typeof window !== "undefined"
            ? new URLSearchParams(window.location.search).get("doc")
            : null;
        const matched = docParam
          ? indexed.find((d) => String(d.id) === docParam)
          : null;
        setSelectedDocIds([matched ? matched.id : indexed[0].id]);
      }
      if (cRes.sessions.length > 0 && !activeSessionId) {
        setActiveSessionId(cRes.sessions[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load chat workspace");
    }
  }, [activeSessionId, selectedDocIds.length]);

  React.useEffect(() => {
    loadInitial();
  }, [loadInitial]);

  React.useEffect(() => {
    if (!activeSessionId) {
      setMessages([]);
      return;
    }
    api
      .getChatMessages(activeSessionId)
      .then((res) => setMessages(res.messages))
      .catch(() => setMessages([]));
  }, [activeSessionId]);

  React.useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const toggleDocScope = (id: number) => {
    setSelectedDocIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]
    );
  };

  const createSession = async (): Promise<number | null> => {
    if (selectedDocIds.length === 0) {
      toast.warning("Select at least one indexed paper first.");
      return null;
    }
    const chosenDocs = docs.filter((d) => selectedDocIds.includes(d.id));
    const title =
      chosenDocs.length === 1
        ? chosenDocs[0].title.slice(0, 42)
        : `Multi-paper QA (${chosenDocs.length} docs)`;
    const res = await api.createChatSession(title, selectedDocIds, modelName);
    setSessions((prev) => [res.session, ...prev]);
    setActiveSessionId(res.session.id);
    setMessages([]);
    return res.session.id;
  };

  const sendQuestion = async (qText?: string) => {
    const q = (qText ?? input).trim();
    if (!q || sending) return;
    if (selectedDocIds.length === 0) {
      toast.warning("Select at least one indexed paper to query.");
      return;
    }
    setSending(true);
    setError("");
    setInput("");
    try {
      let sid = activeSessionId;
      if (!sid) {
        sid = await createSession();
      }
      if (!sid) return;

      // Optimistic user turn
      const optimisticId = Date.now();
      setMessages((prev) => [
        ...prev,
        { id: optimisticId, role: "user", content: q, citations: [], created_at: new Date().toISOString() },
      ]);

      const res = await api.askChat(sid, {
        question: q,
        document_ids: selectedDocIds,
        model_name: modelName,
        top_k: topK,
      });

      setMessages((prev) => [
        ...prev.filter((m) => m.id !== optimisticId),
        res.user_message,
        res.assistant_message,
      ]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to answer question");
    } finally {
      setSending(false);
    }
  };

  const handleDeleteSession = async () => {
    if (!deleteSessId) return;
    try {
      await api.deleteChatSession(deleteSessId);
      setSessions((prev) => prev.filter((s) => s.id !== deleteSessId));
      if (activeSessionId === deleteSessId) {
        setActiveSessionId(null);
        setMessages([]);
      }
      toast.success("Chat session deleted.");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to delete session");
    } finally {
      setDeleteSessId(null);
    }
  };

  if (docs.length === 0 && !error) {
    return (
      <PageContainer
        title="Chat with Research Paper"
        description="Grounded Retrieval-Augmented Generation (FAISS + exact PDF page citations)."
      >
        <EmptyState
          icon={<BookOpen className="h-6 w-6" />}
          title="No indexed PDFs ready for RAG chat"
          description="Upload and index at least one research paper PDF to start asking page-cited questions."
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
      title="Chat with Research Paper"
      description="Ask single-paper or multi-paper questions backed by persistent FAISS retrieval and verifiable PDF page citations."
    >
      {error ? <ErrorBanner message={error} onRetry={loadInitial} /> : null}

      <div className="grid gap-5 lg:grid-cols-12">
        {/* Conversation Sidebar */}
        <Card className="lg:col-span-3 flex flex-col max-h-[760px]">
          <CardContent className="flex flex-1 flex-col gap-4 overflow-hidden p-4">
            <Button onClick={createSession} className="w-full" size="sm">
              <MessageSquarePlus className="h-4 w-4" />
              New Chat Session
            </Button>

            {/* Document Scope Multi-Select */}
            <div className="space-y-1.5">
              <p className="text-[11px] font-semibold uppercase tracking-wider text-[var(--muted-foreground)]">
                Papers in Scope ({selectedDocIds.length})
              </p>
              <div className="max-h-40 space-y-1 overflow-y-auto pr-1">
                {docs.map((d) => {
                  const checked = selectedDocIds.includes(d.id);
                  return (
                    <label
                      key={d.id}
                      className={cn(
                        "flex cursor-pointer items-center gap-2 rounded-lg border px-2.5 py-1.5 text-xs transition-colors",
                        checked
                          ? "border-violet-500/40 bg-violet-500/10 text-[var(--foreground)]"
                          : "border-[var(--border)] text-[var(--muted-foreground)] hover:bg-[var(--secondary)]/60"
                      )}
                    >
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleDocScope(d.id)}
                        className="accent-violet-600"
                      />
                      <span className="truncate">{d.title}</span>
                    </label>
                  );
                })}
              </div>
            </div>

            {/* Model & Top-K */}
            <div className="grid grid-cols-2 gap-2">
              <div className="space-y-1">
                <label className="text-[10px] font-medium text-[var(--muted-foreground)]">Model</label>
                <Select
                  value={modelName}
                  onChange={(e) => setModelName(e.target.value)}
                  className="h-8 text-xs"
                >
                  {(settings?.models || []).map((m) => (
                    <option key={m.display_name} value={m.display_name}>
                      {m.display_name}
                    </option>
                  ))}
                </Select>
              </div>
              <div className="space-y-1">
                <label className="text-[10px] font-medium text-[var(--muted-foreground)]">
                  Top-K: {topK}
                </label>
                <Input
                  type="number"
                  min={2}
                  max={12}
                  value={topK}
                  onChange={(e) => setTopK(Number(e.target.value) || 5)}
                  className="h-8 text-xs"
                />
              </div>
            </div>

            {/* Saved Sessions */}
            <div className="flex-1 space-y-1 overflow-y-auto border-t border-[var(--border)] pt-3">
              <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-[var(--muted-foreground)]">
                Conversations
              </p>
              {sessions.map((s) => (
                <div
                  key={s.id}
                  onClick={() => setActiveSessionId(s.id)}
                  className={cn(
                    "group flex cursor-pointer items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-xs transition-colors",
                    activeSessionId === s.id
                      ? "bg-violet-500/15 text-violet-700 dark:text-violet-300 font-medium"
                      : "text-[var(--muted-foreground)] hover:bg-[var(--secondary)]/60"
                  )}
                >
                  <span className="truncate">{s.title}</span>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      setDeleteSessId(s.id);
                    }}
                    className="opacity-0 group-hover:opacity-100 text-red-500 p-0.5 cursor-pointer"
                    aria-label="Delete session"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>

        {/* Main Chat Canvas */}
        <Card className="lg:col-span-9 flex flex-col h-[760px]">
          <div className="flex-1 overflow-y-auto p-5 space-y-5">
            {messages.length === 0 ? (
              <div className="flex h-full flex-col items-center justify-center text-center">
                <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-violet-600/20 to-cyan-500/20 text-violet-500">
                  <Bot className="h-6 w-6" />
                </div>
                <h3 className="text-base font-semibold">Ask anything about your selected papers</h3>
                <p className="mt-1 max-w-md text-xs text-[var(--muted-foreground)]">
                  Every grounded answer displays supporting PDF page numbers and exact retrieved passages.
                </p>
                <div className="mt-6 flex max-w-2xl flex-wrap justify-center gap-2">
                  {SUGGESTED_QUESTIONS.map((q) => (
                    <button
                      key={q}
                      type="button"
                      onClick={() => sendQuestion(q)}
                      className="rounded-full border border-[var(--border)] bg-[var(--background)] px-3 py-1.5 text-xs text-[var(--foreground)] transition-all hover:border-violet-500/50 hover:bg-violet-500/10 cursor-pointer"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              messages.map((msg) => (
                <div
                  key={msg.id}
                  className={cn(
                    "flex gap-3",
                    msg.role === "user" ? "justify-end" : "justify-start"
                  )}
                >
                  {msg.role === "assistant" ? (
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-violet-600 to-cyan-500 text-white">
                      <Bot className="h-4 w-4" />
                    </div>
                  ) : null}

                  <div
                    className={cn(
                      "max-w-[85%] space-y-3 rounded-xl px-4 py-3 text-sm",
                      msg.role === "user"
                        ? "bg-[var(--primary)] text-white"
                        : "border border-[var(--border)] bg-[var(--background)]/70 text-[var(--foreground)]"
                    )}
                  >
                    {msg.role === "assistant" ? (
                      <div className="flex flex-wrap items-center gap-1.5">
                        <Badge variant={msg.grounded ? "green" : "amber"}>
                          {msg.grounded
                            ? "Document-Grounded RAG"
                            : "Insufficient Context in Papers"}
                        </Badge>
                        {msg.model_name ? <Badge>{msg.model_name}</Badge> : null}
                      </div>
                    ) : null}

                    <FallbackNotice usedFallback={msg.used_fallback} note={msg.fallback_note} />

                    <div className="whitespace-pre-wrap leading-relaxed">{msg.content}</div>

                    {/* Verifiable Source Citation Cards */}
                    {msg.role === "assistant" && msg.citations && msg.citations.length > 0 ? (
                      <div className="space-y-2 border-t border-[var(--border)] pt-3">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="text-[11px] font-semibold text-[var(--muted-foreground)]">
                            Referenced PDF Pages:
                          </span>
                          {Array.from(
                            new Set(msg.citations.map((c) => `${c.filename} · p. ${c.page_number}`))
                          ).map((lbl) => (
                            <Badge key={lbl} variant="cyan">
                              {lbl}
                            </Badge>
                          ))}
                        </div>
                        <div className="grid gap-2 sm:grid-cols-2">
                          {msg.citations.slice(0, 4).map((cit, idx) => (
                            <div
                              key={idx}
                              className="rounded-lg border border-[var(--border)] bg-[var(--card)] p-2.5 text-xs space-y-1"
                            >
                              <div className="flex items-center justify-between gap-2">
                                <span className="flex items-center gap-1 font-semibold truncate">
                                  <FileText className="h-3 w-3 text-cyan-500 shrink-0" />
                                  {cit.filename}
                                </span>
                                <Badge variant="purple">p. {cit.page_number}</Badge>
                              </div>
                              {cit.section_heading ? (
                                <p className="text-[10px] text-[var(--muted-foreground)]">
                                  {cit.section_heading} · Relevance {(cit.score * 100).toFixed(0)}%
                                </p>
                              ) : null}
                              <p className="line-clamp-3 text-[11px] leading-relaxed text-[var(--muted-foreground)]">
                                {cit.excerpt}
                              </p>
                            </div>
                          ))}
                        </div>
                      </div>
                    ) : null}
                  </div>

                  {msg.role === "user" ? (
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[var(--secondary)] text-[var(--foreground)]">
                      <User className="h-4 w-4" />
                    </div>
                  ) : null}
                </div>
              ))
            )}

            {sending ? (
              <div className="flex items-center gap-3 text-xs text-[var(--muted-foreground)]">
                <Loader2 className="h-4 w-4 animate-spin text-violet-500" />
                Searching FAISS vector index and verifying page citations…
              </div>
            ) : null}
            <div ref={endRef} />
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendQuestion();
            }}
            className="flex items-center gap-2 border-t border-[var(--border)] p-4"
          >
            <Input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask a question grounded in your selected research paper(s)..."
              disabled={sending}
            />
            <Button type="submit" loading={sending} disabled={!input.trim()}>
              <Send className="h-4 w-4" />
              Send
            </Button>
          </form>
        </Card>
      </div>

      <ConfirmDialog
        open={Boolean(deleteSessId)}
        title="Delete chat session?"
        description="This removes the conversation and its saved history from SQLite."
        confirmLabel="Delete"
        destructive
        onConfirm={handleDeleteSession}
        onCancel={() => setDeleteSessId(null)}
      />
    </PageContainer>
  );
}

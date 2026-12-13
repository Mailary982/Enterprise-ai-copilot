import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import {
  Bot,
  Check,
  ChevronDown,
  ChevronUp,
  FileText,
  History,
  Loader2,
  Plus,
  Send,
  ShieldAlert,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  User,
  Wrench,
  X,
} from "lucide-react";

import { API_BASE_URL, apiJson } from "../api/client";

interface Citation {
  document_id: string;
  document_name: string;
  chunk_id: string;
  page_number: number | null;
  vector_distance: number | null;
  lexical_score: number | null;
  rrf_score: number;
  rerank_score: number | null;
}

interface ToolActivity {
  tool_name: string;
  status: string;
  latency_ms?: number;
  summary?: string;
}

interface Message {
  id: string;
  backendMessageId?: string;
  role: "user" | "assistant";
  content: string;
  route?: string;
  toolCalls?: ToolActivity[];
  citations?: Citation[];
  approvalRequestId?: string | null;
  approvalStatus?: string | null;
  feedbackRating?: number | null;
  streaming?: boolean;
}

interface ConversationSummary {
  id: string;
  title: string;
  updated_at: string;
}

interface ConversationDetail {
  id: string;
  title: string;
  messages: Array<{
    id: string;
    role: "user" | "assistant";
    content: string;
    route?: string | null;
    citations?: Citation[];
    tool_calls?: ToolActivity[];
  }>;
}

const suggestedQuestions = [
  "What is the P1 support response target?",
  "How many enterprise refunds occurred last month?",
  "Create a project-risk report.",
];

export default function ChatPage() {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [expandedCitation, setExpandedCitation] = useState<string | null>(null);
  const [showHistory, setShowHistory] = useState(false);

  const loadConversations = useCallback(async () => {
    try {
      const items = await apiJson<ConversationSummary[]>("/conversations?limit=20");
      setConversations(Array.isArray(items) ? items : []);
    } catch {
      // Ignore if backend is offline during initial render.
    }
  }, []);

  useEffect(() => {
    void loadConversations();
  }, [loadConversations]);

  const loadConversation = async (conversationId: string) => {
    try {
      const detail = await apiJson<ConversationDetail>(
        `/conversations/${conversationId}`,
      );
      setActiveConversationId(detail.id);
      setMessages(
        detail.messages.map((m) => ({
          id: m.id,
          backendMessageId: m.id,
          role: m.role,
          content: m.content,
          route: m.route ?? undefined,
          citations: m.citations ?? [],
          toolCalls: m.tool_calls ?? [],
          streaming: false,
        })),
      );
      setShowHistory(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load conversation.");
    }
  };

  const handleFeedback = async (messageId: string, backendMessageId: string | undefined, rating: number) => {
    if (!backendMessageId) {
      return;
    }
    try {
      await apiJson("/feedback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message_id: backendMessageId, rating }),
      });
      setMessages((current) =>
        current.map((msg) =>
          msg.id === messageId ? { ...msg, feedbackRating: rating } : msg,
        ),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit feedback.");
    }
  };

  const handleApprovalDecision = async (
    messageId: string,
    approvalId: string,
    decision: "approve" | "reject",
  ) => {
    try {
      const result = await apiJson<{ status: string }>(
        `/approvals/${approvalId}/${decision}`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ comment: `Reviewed via Copilot UI (${decision})` }),
        },
      );
      setMessages((current) =>
        current.map((msg) =>
          msg.id === messageId ? { ...msg, approvalStatus: result.status } : msg,
        ),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit approval decision.");
    }
  };

  const askQuestion = async (questionToAsk: string) => {
    const trimmedQuestion = questionToAsk.trim();

    if (!trimmedQuestion || loading) {
      return;
    }

    const token = localStorage.getItem("access_token");

    if (!token) {
      window.location.href = "/login";
      return;
    }

    const userMessage: Message = {
      id: `user-${Date.now()}`,
      role: "user",
      content: trimmedQuestion,
    };

    const assistantMessageId = `assistant-${Date.now() + 1}`;

    const assistantMessage: Message = {
      id: assistantMessageId,
      role: "assistant",
      content: "",
      citations: [],
      toolCalls: [],
      streaming: true,
    };

    setMessages((current) => [...current, userMessage, assistantMessage]);
    setQuestion("");
    setError("");
    setLoading(true);

    try {
      const response = await fetch(`${API_BASE_URL}/chat/stream`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
          Accept: "text/event-stream",
        },
        body: JSON.stringify({
          question: trimmedQuestion,
          conversation_id: activeConversationId,
        }),
      });

      if (response.status === 401) {
        localStorage.removeItem("access_token");
        window.location.href = "/login";
        return;
      }

      if (!response.ok) {
        throw new Error("Unable to get a response from the AI.");
      }

      if (!response.body) {
        throw new Error("The AI response stream is unavailable.");
      }

      const reader = response.body.getReader();
      const decoder = new TextDecoder();

      let buffer = "";
      let streamCompleted = false;

      const processEvent = (eventText: string) => {
        const dataLines = eventText
          .split("\n")
          .filter((line) => line.startsWith("data:"))
          .map((line) => line.slice(5).trimStart());

        if (dataLines.length === 0) {
          return;
        }

        const data = dataLines.join("\n");
        if (!data) {
          return;
        }

        let payload: {
          type?: string;
          text?: string;
          route?: string;
          message?: string;
          citations?: Citation[];
          tool?: ToolActivity;
          tool_calls?: ToolActivity[];
          conversation_id?: string;
          message_id?: string;
          approval_request_id?: string;
          approval_status?: string;
        };

        try {
          payload = JSON.parse(data);
        } catch {
          return;
        }

        if (payload.type === "route" && payload.route) {
          setMessages((current) =>
            current.map((m) =>
              m.id === assistantMessageId ? { ...m, route: payload.route } : m,
            ),
          );
        }

        if (payload.type === "tool" && payload.tool) {
          setMessages((current) =>
            current.map((m) =>
              m.id === assistantMessageId
                ? { ...m, toolCalls: [...(m.toolCalls ?? []), payload.tool!] }
                : m,
            ),
          );
        }

        if (payload.type === "token" && payload.text) {
          setMessages((current) =>
            current.map((message) =>
              message.id === assistantMessageId
                ? {
                    ...message,
                    content: message.content + payload.text,
                    streaming: true,
                  }
                : message,
            ),
          );
        }

        if (payload.type === "citations") {
          setMessages((current) =>
            current.map((message) =>
              message.id === assistantMessageId
                ? {
                    ...message,
                    citations: payload.citations ?? [],
                  }
                : message,
            ),
          );
        }

        if (payload.type === "approval" && payload.approval_request_id) {
          setMessages((current) =>
            current.map((m) =>
              m.id === assistantMessageId
                ? {
                    ...m,
                    approvalRequestId: payload.approval_request_id,
                    approvalStatus: payload.approval_status ?? "pending_approval",
                  }
                : m,
            ),
          );
        }

        if (payload.type === "metadata") {
          if (payload.conversation_id) {
            setActiveConversationId(payload.conversation_id);
          }
          setMessages((current) =>
            current.map((m) =>
              m.id === assistantMessageId
                ? {
                    ...m,
                    backendMessageId: payload.message_id ?? m.backendMessageId,
                    route: payload.route ?? m.route,
                    toolCalls: payload.tool_calls ?? m.toolCalls,
                    approvalRequestId: payload.approval_request_id ?? m.approvalRequestId,
                  }
                : m,
            ),
          );
        }

        if (payload.type === "error") {
          throw new Error(
            payload.message || "The AI service is temporarily unavailable.",
          );
        }

        if (payload.type === "done") {
          streamCompleted = true;

          setMessages((current) =>
            current.map((message) =>
              message.id === assistantMessageId
                ? {
                    ...message,
                    streaming: false,
                  }
                : message,
            ),
          );
        }
      };

      while (true) {
        const { value, done } = await reader.read();

        if (done) {
          break;
        }

        buffer += decoder.decode(value, { stream: true });

        const events = buffer.split("\n\n");
        buffer = events.pop() ?? "";

        for (const event of events) {
          processEvent(event);
        }
      }

      buffer += decoder.decode();

      if (buffer.trim()) {
        processEvent(buffer);
      }

      if (!streamCompleted) {
        throw new Error("The AI response ended unexpectedly.");
      }

      void loadConversations();
    } catch (err) {
      setMessages((current) =>
        current.filter((message) => message.id !== assistantMessageId),
      );

      setError(
        err instanceof Error
          ? err.message
          : "Something went wrong. Please try again.",
      );
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    await askQuestion(question);
  };

  const handleNewChat = () => {
    setActiveConversationId(null);
    setMessages([]);
    setError("");
  };

  return (
    <div className="flex h-full min-h-0 flex-col">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-800 px-8 py-5">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-violet-600/15 text-violet-400">
            <Sparkles size={20} />
          </div>

          <div>
            <h1 className="text-xl font-semibold text-white">
              AI Knowledge & Operations Assistant
            </h1>
            <p className="text-sm text-slate-500">
              Ask questions over documents, structured analytics, reports, and controlled actions.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setShowHistory((v) => !v)}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-800 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-300 hover:bg-slate-800"
          >
            <History size={15} />
            History ({conversations.length})
          </button>
          <button
            type="button"
            onClick={handleNewChat}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-medium text-white hover:bg-indigo-500"
          >
            <Plus size={15} />
            New chat
          </button>
        </div>
      </div>

      {showHistory && (
        <div className="border-b border-slate-800 bg-slate-950/90 px-8 py-4">
          <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
            Recent Conversations
          </p>
          {conversations.length === 0 ? (
            <p className="text-xs text-slate-500">No saved conversations yet.</p>
          ) : (
            <div className="flex flex-wrap gap-2">
              {conversations.map((conv) => (
                <button
                  key={conv.id}
                  type="button"
                  onClick={() => void loadConversation(conv.id)}
                  className={`rounded-lg border px-3 py-1.5 text-xs transition ${
                    conv.id === activeConversationId
                      ? "border-violet-500 bg-violet-600/20 text-white"
                      : "border-slate-800 bg-slate-900 text-slate-300 hover:border-slate-700"
                  }`}
                >
                  {conv.title}
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-8 py-8">
        {messages.length === 0 ? (
          <div className="mx-auto flex max-w-3xl flex-col items-center pt-12 text-center">
            <div className="mb-6 flex h-16 w-16 items-center justify-center rounded-2xl bg-violet-600/15 text-violet-400">
              <Bot size={32} />
            </div>

            <h2 className="text-3xl font-semibold text-white">
              How can I help you?
            </h2>

            <p className="mt-3 max-w-xl text-slate-500">
              Query indexed policies, run safe SQL analytics, generate project-risk reports, or prepare approval-gated notifications.
            </p>

            <div className="mt-8 grid w-full gap-3 md:grid-cols-3">
              {suggestedQuestions.map((suggestion) => (
                <button
                  key={suggestion}
                  type="button"
                  onClick={() => void askQuestion(suggestion)}
                  disabled={loading}
                  className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 text-left transition hover:border-violet-500/40 hover:bg-slate-900 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <p className="text-sm leading-6 text-slate-300">
                    {suggestion}
                  </p>
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="mx-auto max-w-4xl space-y-6">
            {messages.map((message) => (
              <div
                key={message.id}
                className={`flex gap-4 ${
                  message.role === "user" ? "justify-end" : "justify-start"
                }`}
              >
                {message.role === "assistant" && (
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-violet-600/15 text-violet-400">
                    <Bot size={18} />
                  </div>
                )}

                <div
                  className={`max-w-3xl rounded-2xl px-5 py-4 ${
                    message.role === "user"
                      ? "bg-violet-600 text-white"
                      : "border border-slate-800 bg-slate-900/70 text-slate-200"
                  }`}
                >
                  {message.role === "assistant" &&
                    (message.route || (message.toolCalls && message.toolCalls.length > 0)) && (
                      <div className="mb-3 flex flex-wrap items-center gap-2 text-xs">
                        {message.route && (
                          <span className="rounded-md border border-indigo-800 bg-indigo-950/60 px-2 py-0.5 font-medium uppercase text-indigo-300">
                            Route: {message.route}
                          </span>
                        )}
                        {message.toolCalls?.map((tool, i) => (
                          <span
                            key={`${tool.tool_name}-${i}`}
                            className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-950 px-2 py-0.5 text-slate-400"
                          >
                            <Wrench size={12} />
                            {tool.tool_name} ({tool.status})
                          </span>
                        ))}
                      </div>
                    )}

                  <div className="flex items-start gap-3">
                    {message.role === "user" && (
                      <User size={18} className="mt-0.5 shrink-0" />
                    )}

                    {message.role === "assistant" &&
                    message.streaming &&
                    !message.content ? (
                      <div className="flex items-center gap-2 text-sm text-slate-500">
                        <Loader2 size={16} className="animate-spin" />
                        Processing request...
                      </div>
                    ) : (
                      <p className="whitespace-pre-wrap text-sm leading-7">
                        {message.content}
                        {message.streaming && message.content && (
                          <span className="ml-1 inline-block h-4 w-1 animate-pulse rounded-full bg-violet-400 align-middle" />
                        )}
                      </p>
                    )}
                  </div>

                  {message.role === "assistant" && message.approvalRequestId && (
                    <div className="mt-4 rounded-xl border border-amber-700/50 bg-amber-950/30 p-3 text-xs">
                      <div className="flex items-center justify-between gap-3">
                        <div className="flex items-center gap-2 text-amber-300">
                          <ShieldAlert size={16} />
                          <span>
                            Approval Gate ({message.approvalStatus ?? "pending_approval"})
                          </span>
                        </div>
                        {(!message.approvalStatus ||
                          message.approvalStatus === "pending_approval" ||
                          message.approvalStatus === "pending") && (
                          <div className="flex items-center gap-2">
                            <button
                              type="button"
                              onClick={() =>
                                void handleApprovalDecision(
                                  message.id,
                                  message.approvalRequestId!,
                                  "approve",
                                )
                              }
                              className="inline-flex items-center gap-1 rounded-md bg-emerald-600 px-2.5 py-1 font-medium text-white hover:bg-emerald-500"
                            >
                              <Check size={13} />
                              Approve
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                void handleApprovalDecision(
                                  message.id,
                                  message.approvalRequestId!,
                                  "reject",
                                )
                              }
                              className="inline-flex items-center gap-1 rounded-md bg-red-600 px-2.5 py-1 font-medium text-white hover:bg-red-500"
                            >
                              <X size={13} />
                              Reject
                            </button>
                          </div>
                        )}
                      </div>
                    </div>
                  )}

                  {message.role === "assistant" &&
                    message.citations &&
                    message.citations.length > 0 && (
                      <div className="mt-5 border-t border-slate-800 pt-4">
                        <p className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-500">
                          Evidence
                        </p>

                        <div className="space-y-2">
                          {message.citations.map((citation, index) => {
                            const citationKey = `${message.id}-${citation.chunk_id}-${index}`;
                            const expanded = expandedCitation === citationKey;

                            return (
                              <div
                                key={citationKey}
                                className="overflow-hidden rounded-xl border border-slate-800 bg-slate-950/60"
                              >
                                <button
                                  type="button"
                                  onClick={() =>
                                    setExpandedCitation(
                                      expanded ? null : citationKey,
                                    )
                                  }
                                  className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left hover:bg-slate-900"
                                >
                                  <div className="flex min-w-0 items-center gap-3">
                                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-800 text-slate-400">
                                      <FileText size={16} />
                                    </div>

                                    <div className="min-w-0">
                                      <p className="truncate text-sm font-medium text-slate-300">
                                        Evidence {index + 1}
                                      </p>

                                      <p className="truncate text-xs text-slate-500">
                                        {citation.document_name} · Page{" "}
                                        {citation.page_number ?? "—"}
                                      </p>
                                    </div>
                                  </div>

                                  {expanded ? (
                                    <ChevronUp
                                      size={16}
                                      className="shrink-0 text-slate-500"
                                    />
                                  ) : (
                                    <ChevronDown
                                      size={16}
                                      className="shrink-0 text-slate-500"
                                    />
                                  )}
                                </button>

                                {expanded && (
                                  <div className="border-t border-slate-800 px-4 py-3">
                                    <div className="grid grid-cols-2 gap-3 text-xs md:grid-cols-4">
                                      <div>
                                        <p className="text-slate-600">Page</p>
                                        <p className="mt-1 text-slate-300">
                                          {citation.page_number ?? "—"}
                                        </p>
                                      </div>
                                      <div>
                                        <p className="text-slate-600">
                                          Vector distance
                                        </p>
                                        <p className="mt-1 text-slate-300">
                                          {citation.vector_distance !== null
                                            ? citation.vector_distance.toFixed(3)
                                            : "—"}
                                        </p>
                                      </div>
                                      <div>
                                        <p className="text-slate-600">RRF score</p>
                                        <p className="mt-1 text-slate-300">
                                          {citation.rrf_score.toFixed(4)}
                                        </p>
                                      </div>
                                      <div>
                                        <p className="text-slate-600">
                                          Rerank score
                                        </p>
                                        <p className="mt-1 text-slate-300">
                                          {citation.rerank_score !== null
                                            ? citation.rerank_score.toFixed(2)
                                            : "—"}
                                        </p>
                                      </div>
                                    </div>
                                  </div>
                                )}
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    )}

                  {message.role === "assistant" &&
                    !message.streaming &&
                    message.backendMessageId && (
                      <div className="mt-3 flex items-center gap-2 border-t border-slate-800/80 pt-2 text-xs text-slate-500">
                        <span>Helpful?</span>
                        <button
                          type="button"
                          onClick={() =>
                            void handleFeedback(
                              message.id,
                              message.backendMessageId,
                              5,
                            )
                          }
                          className={`rounded p-1 hover:bg-slate-800 ${
                            message.feedbackRating === 5 ? "text-emerald-400" : ""
                          }`}
                          aria-label="Thumbs up"
                        >
                          <ThumbsUp size={14} />
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            void handleFeedback(
                              message.id,
                              message.backendMessageId,
                              1,
                            )
                          }
                          className={`rounded p-1 hover:bg-slate-800 ${
                            message.feedbackRating === 1 ? "text-red-400" : ""
                          }`}
                          aria-label="Thumbs down"
                        >
                          <ThumbsDown size={14} />
                        </button>
                      </div>
                    )}
                </div>

                {message.role === "user" && (
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-800 text-slate-400">
                    <User size={18} />
                  </div>
                )}
              </div>
            ))}
          </div>
        )}

        {error && (
          <div className="mx-auto mt-6 max-w-4xl rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-400">
            {error}
          </div>
        )}
      </div>

      {/* Input */}
      <div className="border-t border-slate-800 bg-slate-950/70 px-8 py-5">
        <form
          onSubmit={handleSubmit}
          className="mx-auto flex max-w-4xl items-end gap-3"
        >
          <div className="flex-1 rounded-xl border border-slate-700 bg-slate-900/80 px-4 py-3 focus-within:border-violet-500/60">
            <textarea
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();

                  if (!loading) {
                    void askQuestion(question);
                  }
                }
              }}
              placeholder="Ask a question..."
              rows={1}
              disabled={loading}
              className="max-h-32 w-full resize-none bg-transparent text-sm text-white outline-none placeholder:text-slate-600 disabled:cursor-not-allowed"
            />
          </div>

          <button
            type="submit"
            disabled={!question.trim() || loading}
            className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-violet-600 text-white transition hover:bg-violet-500 disabled:cursor-not-allowed disabled:opacity-40"
            aria-label="Ask question"
          >
            {loading ? (
              <Loader2 size={20} className="animate-spin" />
            ) : (
              <Send size={20} />
            )}
          </button>
        </form>

        <p className="mx-auto mt-3 max-w-4xl text-center text-xs text-slate-600">
          Answers are grounded in your tenant's authorized documents and approved tools.
        </p>
      </div>
    </div>
  );
}

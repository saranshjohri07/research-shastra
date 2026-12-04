"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  Brain,
  MessageSquareText,
  Sparkles,
  Layers,
  Upload,
  BookOpen,
  ArrowLeft,
  RotateCcw,
} from "lucide-react";
import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import { Alert, AlertTitle, AlertDescription } from "@/components/ui/alert";
import { ResearchChatMessage } from "@/components/research/ResearchChatMessage";
import { ResearchComposer } from "@/components/research/ResearchComposer";
import { SuggestedPrompts } from "@/components/dashboard/SuggestedPrompts";
import { listPapers } from "@/lib/api";
import { streamResearchGraph } from "@/lib/researchStream";
import type {
  Paper,
  ChatMessageItem,
  WorkflowStageKey,
  WorkflowStageState,
  TraceEventItem,
  GraphResearchResponse,
} from "@/types/api";

function formatTimestamp(): string {
  return new Date().toLocaleTimeString("en-US", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

const INITIAL_STAGES: Record<WorkflowStageKey, WorkflowStageState> = {
  planner: "pending",
  retriever: "pending",
  evidence_gatherer: "pending",
  human_checkpoint: "pending",
  reasoner: "pending",
  citation_agent: "pending",
  validator: "pending",
};

export function ResearchView() {
  const router = useRouter();
  const searchParams = useSearchParams();

  const [papers, setPapers] = useState<Paper[]>([]);
  const [papersLoading, setPapersLoading] = useState(true);
  const [papersError, setPapersError] = useState<string | null>(null);

  const [selectedPaperIds, setSelectedPaperIds] = useState<string[]>([]);
  const [messages, setMessages] = useState<ChatMessageItem[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);

  const abortControllerRef = useRef<AbortController | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const initialTriggerRef = useRef(false);

  // Auto-scroll to latest message
  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, scrollToBottom]);

  // Load library papers
  const loadPapers = useCallback(async () => {
    setPapersLoading(true);
    setPapersError(null);
    try {
      const data = await listPapers();
      setPapers(data);

      // Check if URL specifies a paper_id
      const urlPaperId = searchParams.get("paper_id");
      if (urlPaperId && data.some((p) => p.id === urlPaperId)) {
        setSelectedPaperIds([urlPaperId]);
      } else if (data.length > 0) {
        // Default to all papers or first paper
        setSelectedPaperIds(data.map((p) => p.id));
      }
    } catch (err) {
      setPapersError(
        err instanceof Error ? err.message : "Could not load library papers.",
      );
    } finally {
      setPapersLoading(false);
    }
  }, [searchParams]);

  useEffect(() => {
    loadPapers();
  }, [loadPapers]);

  // Toggle paper selection
  function handleTogglePaper(paperId: string) {
    setSelectedPaperIds((prev) =>
      prev.includes(paperId)
        ? prev.filter((id) => id !== paperId)
        : [...prev, paperId],
    );
  }

  function handleSelectAllPapers() {
    if (selectedPaperIds.length === papers.length) {
      setSelectedPaperIds([]);
    } else {
      setSelectedPaperIds(papers.map((p) => p.id));
    }
  }

  // Cancel in-flight research run
  function handleCancelStream() {
    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
      abortControllerRef.current = null;
    }
    setIsStreaming(false);
    setMessages((prev) => {
      const last = prev[prev.length - 1];
      if (last && last.role === "assistant" && last.isStreaming) {
        return [
          ...prev.slice(0, -1),
          {
            ...last,
            isStreaming: false,
            runStatus: "failed",
            error: "Research run canceled by researcher.",
          },
        ];
      }
      return prev;
    });
  }

  // Execute research inquiry via SSE
  const executeResearchInquiry = useCallback(
    async (questionText: string) => {
      if (!questionText.trim() || selectedPaperIds.length === 0 || isStreaming) {
        return;
      }

      const activePapers = papers.filter((p) => selectedPaperIds.includes(p.id));
      const userMessageId = `user-${Date.now()}`;
      const assistantMessageId = `assistant-${Date.now()}`;

      const userTurn: ChatMessageItem = {
        id: userMessageId,
        role: "user",
        content: questionText,
        timestamp: formatTimestamp(),
        selectedPapers: activePapers,
      };

      const assistantTurn: ChatMessageItem = {
        id: assistantMessageId,
        role: "assistant",
        timestamp: formatTimestamp(),
        stagesState: { ...INITIAL_STAGES },
        activeStage: "planner",
        runStatus: "running",
        traceEvents: [],
        isStreaming: true,
      };

      setMessages((prev) => [...prev, userTurn, assistantTurn]);
      setIsStreaming(true);

      const abortController = new AbortController();
      abortControllerRef.current = abortController;

      try {
        await streamResearchGraph(
          {
            paper_ids: selectedPaperIds,
            question: questionText,
            top_k: 5,
          },
          {
            onRunStarted: (data) => {
              setMessages((prev) =>
                prev.map((msg) =>
                  msg.id === assistantMessageId
                    ? {
                        ...msg,
                        researchRunId: data.research_run_id,
                        threadId: data.thread_id,
                      }
                    : msg,
                ),
              );
            },

            onTrace: (event: TraceEventItem) => {
              setMessages((prev) =>
                prev.map((msg) => {
                  if (msg.id !== assistantMessageId) return msg;

                  // Update stage state
                  const stageKey = event.stage as WorkflowStageKey;
                  const updatedStages: Record<WorkflowStageKey, WorkflowStageState> = {
                    ...(msg.stagesState || INITIAL_STAGES),
                  };

                  if (stageKey in updatedStages) {
                    if (event.status === "completed") {
                      updatedStages[stageKey] = "completed";
                    } else if (event.status === "started") {
                      updatedStages[stageKey] = "running";
                    } else if (event.status === "abstained") {
                      updatedStages[stageKey] = "abstained";
                    } else if (event.status === "failed") {
                      updatedStages[stageKey] = "failed";
                    }
                  }

                  // Deduplicate trace events
                  const prevEvents = msg.traceEvents || [];
                  const exists = prevEvents.some((e) => e.sequence === event.sequence);
                  const newEvents = exists
                    ? prevEvents.map((e) => (e.sequence === event.sequence ? event : e))
                    : [...prevEvents, event];

                  return {
                    ...msg,
                    activeStage: stageKey,
                    stagesState: updatedStages,
                    traceEvents: newEvents,
                  };
                }),
              );
            },

            onCheckpointRequired: (event) => {
              setMessages((prev) =>
                prev.map((msg) => {
                  if (msg.id !== assistantMessageId) return msg;
                  const updatedStages: Record<WorkflowStageKey, WorkflowStageState> = {
                    ...(msg.stagesState || INITIAL_STAGES),
                  };
                  updatedStages.human_checkpoint = "interrupted";
                  return {
                    ...msg,
                    activeStage: "human_checkpoint",
                    stagesState: updatedStages,
                    runStatus: "awaiting_review",
                    isStreaming: false,
                  };
                }),
              );
            },

            onRunCompleted: (data) => {
              setMessages((prev) =>
                prev.map((msg) => {
                  if (msg.id !== assistantMessageId) return msg;
                  return {
                    ...msg,
                    runStatus: data.status,
                    isStreaming: false,
                  };
                }),
              );
            },

            onError: (err) => {
              setMessages((prev) =>
                prev.map((msg) =>
                  msg.id === assistantMessageId
                    ? {
                        ...msg,
                        runStatus: "failed",
                        isStreaming: false,
                        error: err.message,
                      }
                    : msg,
                ),
              );
            },

            onFinalResult: (fullResult: GraphResearchResponse) => {
              setMessages((prev) =>
                prev.map((msg) => {
                  if (msg.id !== assistantMessageId) return msg;

                  // Check if execution paused at human checkpoint
                  const isAwaitingReview =
                    fullResult.status === "awaiting_review" ||
                    Boolean(fullResult.interrupts && fullResult.interrupts.length > 0);

                  const finalStages: Record<WorkflowStageKey, WorkflowStageState> = {
                    ...(msg.stagesState || INITIAL_STAGES),
                  };
                  if (isAwaitingReview) {
                    finalStages.human_checkpoint = "interrupted";
                  }

                  return {
                    ...msg,
                    researchRunId: fullResult.research_run_id,
                    threadId: fullResult.thread_id,
                    runStatus: isAwaitingReview ? "awaiting_review" : fullResult.status,
                    stagesState: finalStages,
                    result: fullResult,
                    isStreaming: false,
                  };
                }),
              );
            },
          },
          abortController.signal,
        );
      } catch (err: unknown) {
        const error = err instanceof Error ? err : new Error(String(err));
        setMessages((prev) =>
          prev.map((msg) =>
            msg.id === assistantMessageId
              ? {
                  ...msg,
                  runStatus: "failed",
                  isStreaming: false,
                  error: error.message,
                }
              : msg,
          ),
        );
      } finally {
        setIsStreaming(false);
        abortControllerRef.current = null;
      }
    },
    [selectedPaperIds, papers, isStreaming],
  );

  // Check URL query parameters for initial auto-trigger (e.g. from Dashboard)
  useEffect(() => {
    if (!initialTriggerRef.current && papers.length > 0 && selectedPaperIds.length > 0) {
      const queryParam = searchParams.get("question");
      if (queryParam) {
        initialTriggerRef.current = true;
        executeResearchInquiry(queryParam);
      }
    }
  }, [papers, selectedPaperIds, searchParams, executeResearchInquiry]);

  function handleResetChat() {
    if (isStreaming) handleCancelStream();
    setMessages([]);
  }

  return (
    <div className="flex flex-col min-h-[calc(100vh-6rem)]">
      {/* ── Top Bar / Header ── */}
      <div className="flex items-center justify-between border-b border-border pb-3 mb-4">
        <div>
          <div className="flex items-center gap-2">
            <MessageSquareText className="h-5 w-5 text-primary" />
            <h1 className="text-xl font-bold tracking-tight text-foreground">
              Research Workspace
            </h1>
          </div>
          <p className="text-xs text-muted-foreground mt-0.5">
            Conversational inquiry backed by verifiable passages and multi-agent synthesis.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {messages.length > 0 && (
            <Button
              variant="ghost"
              size="sm"
              onClick={handleResetChat}
              disabled={isStreaming}
              className="h-8 gap-1 text-xs"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              <span>New Session</span>
            </Button>
          )}

          <Button asChild variant="outline" size="sm" className="h-8 gap-1.5 text-xs">
            <Link href="/library">
              <Upload className="h-3.5 w-3.5" />
              <span>Library</span>
            </Link>
          </Button>
        </div>
      </div>

      {/* ── Loading / Error states for Paper Library ── */}
      {papersLoading && (
        <div className="flex flex-1 items-center justify-center py-20 text-muted-foreground">
          <Spinner className="mr-2 text-primary" />
          <span className="text-xs">Loading research paper library…</span>
        </div>
      )}

      {!papersLoading && papersError && (
        <Alert variant="destructive" className="my-4">
          <AlertTitle>Could not connect to library</AlertTitle>
          <AlertDescription>{papersError}</AlertDescription>
        </Alert>
      )}

      {/* ── Empty State: No papers in library ── */}
      {!papersLoading && !papersError && papers.length === 0 && (
        <div className="flex flex-1 flex-col items-center justify-center rounded-xl border border-dashed border-border py-20 text-center my-auto">
          <div className="flex h-12 w-12 items-center justify-center rounded-full bg-muted">
            <BookOpen className="h-6 w-6 text-muted-foreground" />
          </div>
          <h2 className="mt-4 text-base font-semibold text-foreground">
            No papers uploaded yet
          </h2>
          <p className="mt-1 text-xs text-muted-foreground max-w-sm">
            Upload your first research paper PDF to begin conversational research and evidence extraction.
          </p>
          <Button asChild size="sm" className="mt-5 gap-1.5 h-8 text-xs">
            <Link href="/library">
              <Upload className="h-3.5 w-3.5" />
              Upload paper
            </Link>
          </Button>
        </div>
      )}

      {/* ── Conversational Thread Canvas ── */}
      {!papersLoading && !papersError && papers.length > 0 && (
        <div className="flex-1 flex flex-col justify-between">
          {/* Messages list */}
          <div className="flex-1 space-y-4 pb-8">
            {messages.length === 0 ? (
              <div className="flex flex-col items-center justify-center py-16 text-center max-w-lg mx-auto space-y-4">
                <div className="flex h-12 w-12 items-center justify-center rounded-full bg-primary/10 text-primary">
                  <Brain className="h-6 w-6" />
                </div>
                <div>
                  <h2 className="text-base font-semibold text-foreground">
                    Ask an Academic Research Question
                  </h2>
                  <p className="mt-1 text-xs text-muted-foreground leading-relaxed">
                    Select your paper scopes below and type your question. ResearchShastra will coordinate 7 specialized agents to extract passages and verify claims.
                  </p>
                </div>

                <div className="w-full text-left pt-4">
                  <SuggestedPrompts onSelectPrompt={(p) => executeResearchInquiry(p)} />
                </div>
              </div>
            ) : (
              <div className="divide-y divide-border/60">
                {messages.map((message) => (
                  <ResearchChatMessage key={message.id} message={message} />
                ))}
                <div ref={messagesEndRef} />
              </div>
            )}
          </div>

          {/* Sticky Research Composer */}
          <ResearchComposer
            papers={papers}
            selectedPaperIds={selectedPaperIds}
            onTogglePaper={handleTogglePaper}
            onSelectAllPapers={handleSelectAllPapers}
            onSubmit={executeResearchInquiry}
            onCancel={handleCancelStream}
            isStreaming={isStreaming}
            disabled={papersLoading}
          />
        </div>
      )}
    </div>
  );
}

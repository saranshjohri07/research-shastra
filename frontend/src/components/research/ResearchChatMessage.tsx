"use client";

import { useState } from "react";
import {
  Brain,
  User,
  Sparkles,
  ChevronDown,
  ChevronUp,
  Activity,
  FileText,
  ShieldCheck,
  CheckCircle2,
  AlertCircle,
  HelpCircle,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Spinner } from "@/components/ui/spinner";
import { AnswerDisplay } from "@/components/AnswerDisplay";
import { AbstentionDisplay } from "@/components/AbstentionDisplay";
import { EvidenceCard } from "@/components/EvidenceCard";
import { WorkflowStageTracker } from "./WorkflowStageTracker";
import { LiveTraceTimeline } from "./LiveTraceTimeline";
import { HumanCheckpointBanner } from "./HumanCheckpointBanner";
import type { ChatMessageItem, WorkflowStageKey, WorkflowStageState } from "@/types/api";

interface ResearchChatMessageProps {
  message: ChatMessageItem;
}

const DEFAULT_STAGES: Record<WorkflowStageKey, WorkflowStageState> = {
  planner: "pending",
  retriever: "pending",
  evidence_gatherer: "pending",
  human_checkpoint: "pending",
  reasoner: "pending",
  citation_agent: "pending",
  validator: "pending",
};

export function ResearchChatMessage({ message }: ResearchChatMessageProps) {
  const isUser = message.role === "user";
  const [pipelineExpanded, setPipelineExpanded] = useState(false);

  if (isUser) {
    return (
      <div className="flex items-start gap-3.5 py-4">
        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-muted border border-border text-foreground font-semibold text-xs shadow-sm">
          <User className="h-4 w-4 text-muted-foreground" />
        </div>

        <div className="flex-1 space-y-2 min-w-0">
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-foreground">Researcher</span>
            <span className="text-[10px] text-muted-foreground">{message.timestamp}</span>
          </div>

          <div className="rounded-xl border border-border/80 bg-card p-4 shadow-sm">
            <p className="text-sm font-medium text-foreground whitespace-pre-wrap leading-relaxed">
              {message.content}
            </p>

            {message.selectedPapers && message.selectedPapers.length > 0 && (
              <div className="mt-3 flex flex-wrap items-center gap-1.5 pt-2 border-t border-border/60">
                <span className="text-[11px] text-muted-foreground font-medium">
                  Queried paper{message.selectedPapers.length !== 1 ? "s" : ""}:
                </span>
                {message.selectedPapers.map((paper) => (
                  <Badge
                    key={paper.id}
                    variant="outline"
                    className="gap-1 text-[11px] font-normal py-0 max-w-[240px] truncate"
                  >
                    <FileText className="h-3 w-3 shrink-0 text-muted-foreground" />
                    <span className="truncate">{paper.title}</span>
                  </Badge>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    );
  }

  // Assistant Turn
  const stages = message.stagesState || DEFAULT_STAGES;
  const traceEvents = message.traceEvents || [];
  const activeStage = message.activeStage;
  const isStreaming = message.isStreaming || message.runStatus === "running";
  const isAwaitingReview = message.runStatus === "awaiting_review";
  const result = message.result;

  // Active or completed stage count
  const completedStagesCount = Object.values(stages).filter((s) => s === "completed").length;

  return (
    <div className="flex items-start gap-3.5 py-4">
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary text-primary-foreground font-semibold text-xs shadow-sm select-none">
        RS
      </div>

      <div className="flex-1 space-y-4 min-w-0">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-foreground flex items-center gap-1">
            <Sparkles className="h-3.5 w-3.5 text-primary" />
            ResearchShastra Agent
          </span>
          <span className="text-[10px] text-muted-foreground">{message.timestamp}</span>
          {message.researchRunId && (
            <span className="font-mono text-[10px] text-muted-foreground/70 bg-muted px-1.5 py-0.5 rounded">
              run: {message.researchRunId.slice(0, 8)}
            </span>
          )}
        </div>

        {/* ── Compact / Expandable Agent Workflow Bar ── */}
        <div className="rounded-lg border border-border bg-card/70 overflow-hidden shadow-sm transition-all">
          <button
            type="button"
            onClick={() => setPipelineExpanded((v) => !v)}
            className="flex w-full items-center justify-between p-3 text-left hover:bg-muted/40 transition-colors"
          >
            <div className="flex items-center gap-2.5">
              <div className="flex h-6 w-6 items-center justify-center rounded-md bg-primary/10 text-primary">
                {isStreaming ? (
                  <Spinner size="sm" className="h-3.5 w-3.5" />
                ) : (
                  <Brain className="h-3.5 w-3.5" />
                )}
              </div>

              <div>
                <span className="text-xs font-semibold text-foreground">
                  {isStreaming
                    ? `Synthesizing evidence... (${activeStage?.replace(/_/g, " ") || "In progress"})`
                    : isAwaitingReview
                    ? "Paused at Human Checkpoint"
                    : message.runStatus === "abstained"
                    ? "Abstained (Insufficient Evidence)"
                    : message.runStatus === "failed"
                    ? "Workflow halted with error"
                    : "7-Stage Pipeline Synthesized"}
                </span>
                <span className="ml-2 text-[11px] text-muted-foreground">
                  {completedStagesCount}/7 stages completed · {traceEvents.length} events
                </span>
              </div>
            </div>

            <div className="flex items-center gap-1 text-xs font-medium text-primary">
              <span className="text-[11px]">{pipelineExpanded ? "Hide trace" : "Inspect pipeline"}</span>
              {pipelineExpanded ? (
                <ChevronUp className="h-3.5 w-3.5" />
              ) : (
                <ChevronDown className="h-3.5 w-3.5" />
              )}
            </div>
          </button>

          {/* Expanded Pipeline & Trace */}
          {pipelineExpanded && (
            <div className="border-t border-border p-4 bg-background/50 space-y-4">
              <WorkflowStageTracker stagesState={stages} activeStage={activeStage} />
              <LiveTraceTimeline events={traceEvents} isStreaming={isStreaming} />
            </div>
          )}
        </div>

        {/* ── Human Checkpoint Review State ── */}
        {isAwaitingReview && (
          <HumanCheckpointBanner
            evidence={result?.selected_evidence || []}
            question={result?.question}
          />
        )}

        {/* ── Live Streaming Spinner State (when no draft answer yet) ── */}
        {isStreaming && !result?.draft_answer && (
          <div className="rounded-lg border border-dashed border-border p-6 flex flex-col items-center justify-center text-center space-y-2">
            <Spinner size="md" className="text-primary" />
            <p className="text-xs font-medium text-foreground">
              Executing multi-agent evidence synthesis…
            </p>
            <p className="text-[11px] text-muted-foreground max-w-md">
              Retrieving relevant text passages, verifying similarities, and checking claims across papers.
            </p>
          </div>
        )}

        {/* ── Grounded Answer Area ── */}
        {result && (
          <div>
            {result.answerable ? (
              <AnswerDisplay
                result={{
                  question: result.question,
                  answerable: true,
                  answer: result.draft_answer ?? null,
                  abstention_reason: null,
                  citations: result.citations || [],
                  evidence: result.selected_evidence || [],
                }}
              />
            ) : (
              <AbstentionDisplay
                result={{
                  question: result.question,
                  answerable: false,
                  answer: null,
                  abstention_reason: result.abstention_reason ?? null,
                  citations: [],
                  evidence: result.selected_evidence || [],
                }}
              />
            )}
          </div>
        )}

        {/* Error notification if run failed */}
        {message.error && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 p-4 flex items-start gap-3">
            <AlertCircle className="h-4 w-4 text-rose-600 mt-0.5 shrink-0" />
            <div className="text-xs text-rose-900">
              <p className="font-semibold">Research Run Error</p>
              <p className="mt-0.5 text-rose-700">{message.error}</p>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

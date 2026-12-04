"use client";

import {
  Brain,
  Search,
  Layers,
  ShieldCheck,
  FileEdit,
  Quote,
  CheckCircle2,
  AlertCircle,
  HelpCircle,
  Clock,
  Sparkles,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { Spinner } from "@/components/ui/spinner";
import type { WorkflowStageKey, WorkflowStageState } from "@/types/api";

export interface StageDefinition {
  key: WorkflowStageKey;
  label: string;
  shortDesc: string;
  icon: React.ComponentType<{ className?: string }>;
}

export const WORKFLOW_STAGES: StageDefinition[] = [
  {
    key: "planner",
    label: "Planner",
    shortDesc: "Deconstructs query and devises search strategy",
    icon: Brain,
  },
  {
    key: "retriever",
    label: "Retriever",
    shortDesc: "Finds relevant passages across paper scopes",
    icon: Search,
  },
  {
    key: "evidence_gatherer",
    label: "Evidence Gatherer",
    shortDesc: "Filters and ranks diverse evidence candidates",
    icon: Layers,
  },
  {
    key: "human_checkpoint",
    label: "Human Checkpoint",
    shortDesc: "Pauses for human verification of retrieved evidence",
    icon: ShieldCheck,
  },
  {
    key: "reasoner",
    label: "Reasoner",
    shortDesc: "Synthesizes grounded academic draft",
    icon: FileEdit,
  },
  {
    key: "citation_agent",
    label: "Citation Agent",
    shortDesc: "Maps passages to exact inline [En] citations",
    icon: Quote,
  },
  {
    key: "validator",
    label: "Validator",
    shortDesc: "Verifies claims against source passages",
    icon: CheckCircle2,
  },
];

interface WorkflowStageTrackerProps {
  stagesState: Record<WorkflowStageKey, WorkflowStageState>;
  activeStage?: WorkflowStageKey | null;
  className?: string;
}

function getStageIcon(state: WorkflowStageState, DefaultIcon: React.ComponentType<{ className?: string }>) {
  switch (state) {
    case "completed":
      return <CheckCircle2 className="h-4 w-4 text-emerald-600" />;
    case "running":
      return <Spinner size="sm" className="h-4 w-4 text-primary" />;
    case "interrupted":
      return <AlertCircle className="h-4 w-4 text-amber-600" />;
    case "abstained":
      return <HelpCircle className="h-4 w-4 text-amber-600" />;
    case "failed":
    case "flagged":
      return <AlertCircle className="h-4 w-4 text-rose-600" />;
    default:
      return <DefaultIcon className="h-4 w-4 text-muted-foreground/60" />;
  }
}

function getStageBadge(state: WorkflowStageState) {
  switch (state) {
    case "completed":
      return (
        <span className="rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-medium text-emerald-700">
          Done
        </span>
      );
    case "running":
      return (
        <span className="rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] font-medium text-indigo-700">
          Active
        </span>
      );
    case "interrupted":
      return (
        <span className="rounded bg-amber-50 px-1.5 py-0.5 text-[10px] font-medium text-amber-700">
          Review Needed
        </span>
      );
    case "abstained":
      return (
        <span className="rounded bg-amber-50/70 px-1.5 py-0.5 text-[10px] font-medium text-amber-800">
          Abstained
        </span>
      );
    case "failed":
      return (
        <span className="rounded bg-rose-50 px-1.5 py-0.5 text-[10px] font-medium text-rose-700">
          Failed
        </span>
      );
    case "flagged":
      return (
        <span className="rounded bg-rose-50 px-1.5 py-0.5 text-[10px] font-medium text-rose-700">
          Flagged
        </span>
      );
    default:
      return (
        <span className="rounded bg-muted px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground">
          Pending
        </span>
      );
  }
}

export function WorkflowStageTracker({
  stagesState,
  activeStage,
  className,
}: WorkflowStageTrackerProps) {
  return (
    <div className={cn("space-y-3", className)}>
      <div className="flex items-center justify-between text-xs font-semibold text-foreground">
        <span className="flex items-center gap-1.5">
          <Sparkles className="h-3.5 w-3.5 text-primary" />
          Seven-Stage Multi-Agent Pipeline
        </span>
        <span className="text-[11px] font-normal text-muted-foreground">
          Real-time LangGraph state
        </span>
      </div>

      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-7">
        {WORKFLOW_STAGES.map((stage, idx) => {
          const state = stagesState[stage.key] || "pending";
          const isActive = activeStage === stage.key || state === "running";

          return (
            <div
              key={stage.key}
              className={cn(
                "relative flex flex-col justify-between rounded-lg border p-2.5 transition-all text-left",
                state === "completed" && "border-emerald-200 bg-emerald-50/30",
                state === "running" && "border-primary/40 bg-primary/[0.04] ring-1 ring-primary/20",
                state === "interrupted" && "border-amber-300 bg-amber-50/50 ring-1 ring-amber-300/40",
                state === "failed" && "border-rose-200 bg-rose-50/30",
                state === "abstained" && "border-amber-200 bg-amber-50/20",
                state === "pending" && "border-border bg-card/60 opacity-80",
              )}
            >
              {/* Top row: step number + status badge */}
              <div className="flex items-center justify-between">
                <span className="flex h-5 w-5 items-center justify-center rounded-full bg-muted text-[10px] font-bold text-muted-foreground">
                  {idx + 1}
                </span>
                {getStageBadge(state)}
              </div>

              {/* Middle: icon + label */}
              <div className="my-2 flex items-center gap-2">
                <div
                  className={cn(
                    "flex h-7 w-7 shrink-0 items-center justify-center rounded-md border",
                    state === "completed" && "border-emerald-200 bg-emerald-50 text-emerald-700",
                    state === "running" && "border-primary/30 bg-primary/10 text-primary",
                    state === "interrupted" && "border-amber-200 bg-amber-100 text-amber-800",
                    state === "failed" && "border-rose-200 bg-rose-50 text-rose-700",
                    state === "pending" && "border-border bg-muted/30 text-muted-foreground",
                  )}
                >
                  {getStageIcon(state, stage.icon)}
                </div>
                <span className="text-xs font-semibold leading-tight text-foreground truncate">
                  {stage.label}
                </span>
              </div>

              {/* Bottom: short desc */}
              <p className="text-[10px] text-muted-foreground line-clamp-2 leading-tight">
                {stage.shortDesc}
              </p>
            </div>
          );
        })}
      </div>
    </div>
  );
}

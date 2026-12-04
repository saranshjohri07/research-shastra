"use client";

import { Activity, Clock, CheckCircle2, AlertCircle, HelpCircle, ArrowRight } from "lucide-react";
import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { Spinner } from "@/components/ui/spinner";
import type { ResearchRunSummary, ResearchRunStatus } from "@/types/api";

interface RecentActivityListProps {
  runs: ResearchRunSummary[];
  loading?: boolean;
}

function formatDate(iso: string): string {
  try {
    return new Date(iso).toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

function getStatusBadge(status: ResearchRunStatus, answerable: boolean | null) {
  switch (status) {
    case "completed":
      return (
        <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
          <CheckCircle2 className="h-3 w-3" />
          Completed
        </span>
      );
    case "running":
      return (
        <span className="inline-flex items-center gap-1 rounded-full border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-[11px] font-medium text-indigo-700">
          <Spinner size="sm" className="h-2.5 w-2.5" />
          Running
        </span>
      );
    case "awaiting_review":
      return (
        <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700">
          Review Needed
        </span>
      );
    case "abstained":
      return (
        <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50/60 px-2 py-0.5 text-[11px] font-medium text-amber-800">
          Abstained
        </span>
      );
    case "flagged":
      return (
        <span className="inline-flex items-center gap-1 rounded-full border border-rose-200 bg-rose-50 px-2 py-0.5 text-[11px] font-medium text-rose-700">
          Flagged
        </span>
      );
    case "failed":
      return (
        <span className="inline-flex items-center gap-1 rounded-full border border-rose-200 bg-rose-50 px-2 py-0.5 text-[11px] font-medium text-rose-700">
          <AlertCircle className="h-3 w-3" />
          Failed
        </span>
      );
    default:
      return (
        <span className="inline-flex items-center gap-1 rounded-full border border-border bg-muted px-2 py-0.5 text-[11px] font-medium text-muted-foreground">
          Pending
        </span>
      );
  }
}

export function RecentActivityList({
  runs,
  loading = false,
}: RecentActivityListProps) {
  const displayRuns = runs.slice(0, 5);

  return (
    <div className="rounded-xl border border-border bg-card p-5 sm:p-6 shadow-sm space-y-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Activity className="h-4 w-4 text-primary" />
          <h2 className="text-base font-semibold text-foreground">
            Recent Research Activity
          </h2>
        </div>
      </div>

      {loading && (
        <div className="flex items-center justify-center py-10 text-sm text-muted-foreground">
          <Spinner size="sm" className="mr-2" />
          Loading activity…
        </div>
      )}

      {!loading && displayRuns.length === 0 && (
        <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border py-10 text-center">
          <Clock className="h-8 w-8 text-muted-foreground/60" />
          <h3 className="mt-2 text-sm font-semibold text-foreground">
            No research activity yet
          </h3>
          <p className="mt-1 text-xs text-muted-foreground max-w-xs">
            Ask a research question above to start your first grounded inquiry.
          </p>
        </div>
      )}

      {!loading && displayRuns.length > 0 && (
        <div className="divide-y divide-border/80">
          {displayRuns.map((run) => (
            <div
              key={run.research_run_id}
              className="py-3 first:pt-0 last:pb-0 flex items-start justify-between gap-3"
            >
              <div className="min-w-0 flex-1 space-y-1">
                <p className="text-xs font-semibold text-foreground truncate leading-snug">
                  {run.question}
                </p>
                <div className="flex items-center gap-2 text-[11px] text-muted-foreground">
                  <Clock className="h-3 w-3" />
                  <span>{formatDate(run.created_at)}</span>
                  {run.answer && (
                    <span className="truncate max-w-[280px] text-muted-foreground/80">
                      — &ldquo;{run.answer.slice(0, 75)}…&rdquo;
                    </span>
                  )}
                </div>
              </div>

              <div className="shrink-0 flex items-center gap-2">
                {getStatusBadge(run.status, run.answerable)}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

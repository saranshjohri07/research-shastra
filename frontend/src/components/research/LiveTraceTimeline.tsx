"use client";

import { useState } from "react";
import {
  Activity,
  ChevronDown,
  ChevronUp,
  Clock,
  Code2,
  CheckCircle2,
  AlertCircle,
  HelpCircle,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { Spinner } from "@/components/ui/spinner";
import type { TraceEventItem } from "@/types/api";

interface LiveTraceTimelineProps {
  events: TraceEventItem[];
  isStreaming?: boolean;
  className?: string;
}

function formatTime(iso: string): string {
  try {
    const d = new Date(iso);
    return d.toLocaleTimeString("en-US", {
      hour12: false,
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
  } catch {
    return iso;
  }
}

function getEventBadge(status: string) {
  switch (status) {
    case "completed":
      return (
        <span className="inline-flex items-center gap-1 rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-medium text-emerald-700">
          <CheckCircle2 className="h-2.5 w-2.5" />
          Completed
        </span>
      );
    case "started":
      return (
        <span className="inline-flex items-center gap-1 rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] font-medium text-indigo-700">
          <Spinner size="sm" className="h-2.5 w-2.5" />
          Started
        </span>
      );
    case "failed":
      return (
        <span className="inline-flex items-center gap-1 rounded bg-rose-50 px-1.5 py-0.5 text-[10px] font-medium text-rose-700">
          <AlertCircle className="h-2.5 w-2.5" />
          Failed
        </span>
      );
    case "abstained":
      return (
        <span className="inline-flex items-center gap-1 rounded bg-amber-50 px-1.5 py-0.5 text-[10px] font-medium text-amber-800">
          <HelpCircle className="h-2.5 w-2.5" />
          Abstained
        </span>
      );
    case "flagged":
      return (
        <span className="inline-flex items-center gap-1 rounded bg-rose-50 px-1.5 py-0.5 text-[10px] font-medium text-rose-700">
          Flagged
        </span>
      );
    default:
      return (
        <span className="rounded bg-muted px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground">
          {status}
        </span>
      );
  }
}

export function LiveTraceTimeline({
  events,
  isStreaming = false,
  className,
}: LiveTraceTimelineProps) {
  const [expandedIndices, setExpandedIndices] = useState<Record<number, boolean>>({});

  function toggleMetadata(seq: number) {
    setExpandedIndices((prev) => ({ ...prev, [seq]: !prev[seq] }));
  }

  // Deduplicate and sort chronologically by sequence
  const uniqueEvents = Array.from(
    new Map(events.map((e) => [e.sequence, e])).values(),
  ).sort((a, b) => a.sequence - b.sequence);

  if (uniqueEvents.length === 0) {
    return (
      <div className={cn("rounded-lg border border-border/70 bg-card p-4 text-center text-xs text-muted-foreground", className)}>
        {isStreaming ? (
          <div className="flex items-center justify-center gap-2">
            <Spinner size="sm" />
            <span>Initializing agent execution trace…</span>
          </div>
        ) : (
          <span>No trace events recorded for this run.</span>
        )}
      </div>
    );
  }

  return (
    <div className={cn("space-y-2", className)}>
      <div className="flex items-center justify-between text-xs font-semibold text-foreground px-1">
        <span className="flex items-center gap-1.5">
          <Activity className="h-3.5 w-3.5 text-primary" />
          Execution Trace Timeline
          <span className="text-muted-foreground font-normal">
            ({uniqueEvents.length} {uniqueEvents.length === 1 ? "event" : "events"})
          </span>
        </span>
        {isStreaming && (
          <span className="flex items-center gap-1 text-[11px] font-medium text-indigo-600">
            <Spinner size="sm" className="h-2.5 w-2.5" />
            Live streaming
          </span>
        )}
      </div>

      <div className="max-h-80 overflow-y-auto rounded-lg border border-border bg-card p-3 scrollbar-thin space-y-2">
        {uniqueEvents.map((event) => {
          const hasMetadata = event.metadata && Object.keys(event.metadata).length > 0;
          const isExpanded = Boolean(expandedIndices[event.sequence]);

          return (
            <div
              key={`${event.sequence}-${event.stage}`}
              className="rounded-md border border-border/60 bg-background/50 p-2.5 text-xs transition-colors hover:border-border"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="flex h-5 min-w-[1.25rem] items-center justify-center rounded bg-muted px-1 text-[10px] font-mono font-bold text-muted-foreground">
                    #{event.sequence}
                  </span>
                  <span className="font-semibold text-foreground capitalize">
                    {event.stage.replace(/_/g, " ")}
                  </span>
                  {getEventBadge(event.status)}
                </div>

                <div className="flex items-center gap-1.5 text-[10px] text-muted-foreground font-mono">
                  <Clock className="h-3 w-3" />
                  <span>{formatTime(event.timestamp)}</span>
                </div>
              </div>

              <p className="mt-1.5 text-xs text-foreground/90 leading-relaxed pl-7">
                {event.message}
              </p>

              {hasMetadata && (
                <div className="mt-2 pl-7">
                  <button
                    type="button"
                    onClick={() => toggleMetadata(event.sequence)}
                    className="flex items-center gap-1 text-[10px] font-medium text-primary hover:underline focus:outline-none"
                  >
                    <Code2 className="h-3 w-3" />
                    <span>{isExpanded ? "Hide payload" : "View payload details"}</span>
                    {isExpanded ? (
                      <ChevronUp className="h-3 w-3" />
                    ) : (
                      <ChevronDown className="h-3 w-3" />
                    )}
                  </button>

                  {isExpanded && (
                    <pre className="mt-1.5 overflow-x-auto rounded bg-muted/60 p-2 text-[10px] font-mono text-muted-foreground scrollbar-thin">
                      {JSON.stringify(event.metadata, null, 2)}
                    </pre>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

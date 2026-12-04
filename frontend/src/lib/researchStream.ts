/**
 * Server-Sent Events (SSE) streaming client for ResearchShastra LangGraph execution.
 *
 * Communicates with POST /research/graph/query/stream.
 * Implements robust TCP chunk buffering to correctly handle events split
 * across network boundaries without data loss or duplication.
 */

import type {
  GraphResearchRequest,
  GraphResearchResponse,
  TraceEventItem,
  ResearchRunStatus,
} from "@/types/api";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ??
  "http://localhost:8000";

export interface StreamCallbacks {
  onRunStarted?: (data: {
    research_run_id: string;
    thread_id: string;
    sequence: number;
  }) => void;
  onTrace?: (event: TraceEventItem) => void;
  onRunCompleted?: (data: {
    research_run_id: string;
    thread_id: string;
    status: ResearchRunStatus;
    answerable?: boolean | null;
    answer?: string | null;
    error?: string | null;
  }) => void;
  onCheckpointRequired?: (event: TraceEventItem) => void;
  onError?: (err: Error) => void;
  onFinalResult?: (result: GraphResearchResponse) => void;
}

/**
 * Executes a persistent multi-paper research run via Server-Sent Events.
 */
export async function streamResearchGraph(
  request: GraphResearchRequest,
  callbacks: StreamCallbacks,
  signal?: AbortSignal,
): Promise<void> {
  let researchRunId: string | null = null;

  try {
    const res = await fetch(`${API_BASE}/research/graph/query/stream`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream",
      },
      body: JSON.stringify(request),
      signal,
    });

    if (!res.ok) {
      let errorMessage = `HTTP ${res.status}: ${res.statusText}`;
      try {
        const errorJson = await res.json();
        if (typeof errorJson.detail === "string") {
          errorMessage = errorJson.detail;
        } else if (Array.isArray(errorJson.detail)) {
          errorMessage = errorJson.detail.map((e: { msg: string }) => e.msg).join("; ");
        } else if (errorJson.message) {
          errorMessage = errorJson.message;
        }
      } catch {
        // Fall back to status text
      }
      throw new Error(errorMessage);
    }

    if (!res.body) {
      throw new Error("No readable stream received from server");
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });

      // SSE event frames are separated by double newlines (\n\n or \r\n\r\n)
      const frames = buffer.split(/\r?\n\r?\n/);
      // The last element is the remaining partial frame buffer
      buffer = frames.pop() || "";

      for (const frame of frames) {
        if (!frame.trim()) continue;

        let eventName = "message";
        const dataLines: string[] = [];

        const lines = frame.split(/\r?\n/);
        for (const line of lines) {
          if (line.startsWith("event:")) {
            eventName = line.slice(6).trim();
          } else if (line.startsWith("data:")) {
            dataLines.push(line.slice(5).trim());
          }
        }

        if (dataLines.length === 0) continue;
        const rawData = dataLines.join("\n");

        try {
          const parsed = JSON.parse(rawData);

          switch (eventName) {
            case "run_started":
              researchRunId = parsed.research_run_id;
              callbacks.onRunStarted?.(parsed);
              break;

            case "checkpoint_required":
              if (!researchRunId && parsed.research_run_id) {
                researchRunId = parsed.research_run_id;
              }
              callbacks.onTrace?.(parsed as TraceEventItem);
              callbacks.onCheckpointRequired?.(parsed as TraceEventItem);
              break;

            case "trace":
            case "event":
            case "agent_started":
            case "agent_completed":
            case "agent_update":
              if (!researchRunId && parsed.research_run_id) {
                researchRunId = parsed.research_run_id;
              }
              callbacks.onTrace?.(parsed as TraceEventItem);
              break;

            case "run_completed":
              callbacks.onRunCompleted?.(parsed);
              break;

            case "error":
              callbacks.onError?.(
                new Error(parsed.message || "Research run failed"),
              );
              break;

            default:
              // Handle general trace events
              if (parsed.stage && parsed.status) {
                callbacks.onTrace?.(parsed as TraceEventItem);
              }
              break;
          }
        } catch {
          // Ignore malformed individual JSON chunks to maintain stream stability
        }
      }
    }

    // Stream finished naturally.
    // Fetch the final canonical persisted run state to ensure full citations and evidence are present.
    if (researchRunId && callbacks.onFinalResult) {
      try {
        const finalRes = await fetch(`${API_BASE}/research/runs/${researchRunId}`, {
          headers: { Accept: "application/json" },
          signal,
        });
        if (finalRes.ok) {
          const fullResult: GraphResearchResponse = await finalRes.json();
          callbacks.onFinalResult(fullResult);
        }
      } catch {
        // Network or component unmounted — handled gracefully
      }
    }
  } catch (err: unknown) {
    if (signal?.aborted) {
      return; // Canceled by user intentionally
    }
    const error = err instanceof Error ? err : new Error(String(err));
    callbacks.onError?.(error);
  }
}

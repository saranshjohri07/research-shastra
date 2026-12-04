"use client";

import { ShieldCheck, Info, Layers, CheckCircle, Flag } from "lucide-react";
import { Alert, AlertTitle, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import type { EvidenceItem } from "@/types/api";

interface HumanCheckpointBannerProps {
  evidence?: EvidenceItem[];
  question?: string;
  className?: string;
}

export function HumanCheckpointBanner({
  evidence = [],
  question,
  className,
}: HumanCheckpointBannerProps) {
  return (
    <div className={className}>
      <Alert className="border-amber-300 bg-amber-50/70 text-amber-950">
        <ShieldCheck className="h-5 w-5 text-amber-700" />
        <div className="flex-1">
          <AlertTitle className="text-sm font-semibold text-amber-900 flex items-center justify-between">
            <span>Human Review Checkpoint — Verification Required</span>
            <span className="rounded bg-amber-200/60 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-amber-800">
              Awaiting Review
            </span>
          </AlertTitle>

          <AlertDescription className="mt-1.5 text-xs text-amber-900/90 leading-relaxed space-y-2">
            <p>
              The research workflow paused at Stage 4 (<strong>Human Checkpoint</strong>). The agent has gathered{" "}
              <strong>{evidence.length} candidate evidence passage{evidence.length !== 1 ? "s" : ""}</strong>{" "}
              from the selected papers.
            </p>

            <div className="flex items-center gap-2 pt-1 text-[11px] text-amber-800/80 bg-amber-100/50 rounded p-2">
              <Info className="h-4 w-4 shrink-0 text-amber-700" />
              <span>
                <strong>Milestone 2 Boundary:</strong> Human Checkpoint state and evidence are fully persisted. Active &ldquo;Continue&rdquo; and &ldquo;Flag&rdquo; resume actions will be enabled in Milestone 3.
              </span>
            </div>

            <div className="flex items-center gap-2 pt-1 opacity-70">
              <Button
                variant="outline"
                size="sm"
                disabled
                className="h-7 text-xs border-amber-300 bg-amber-50 text-amber-800 cursor-not-allowed"
              >
                <CheckCircle className="mr-1.5 h-3.5 w-3.5 text-emerald-600" />
                Continue (Phase B Milestone 3)
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled
                className="h-7 text-xs border-amber-300 bg-amber-50 text-amber-800 cursor-not-allowed"
              >
                <Flag className="mr-1.5 h-3.5 w-3.5 text-rose-600" />
                Flag (Phase B Milestone 3)
              </Button>
            </div>
          </AlertDescription>
        </div>
      </Alert>
    </div>
  );
}

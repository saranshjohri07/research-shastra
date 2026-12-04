"use client";

import { Sparkles, Calendar } from "lucide-react";

export function DashboardWelcome() {
  const today = new Date().toLocaleDateString("en-US", {
    weekday: "long",
    year: "numeric",
    month: "long",
    day: "numeric",
  });

  return (
    <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-2">
      <div>
        <div className="flex items-center gap-2 text-xs font-medium text-primary mb-1">
          <Sparkles className="h-3.5 w-3.5" />
          <span>ResearchShastra v2 Workspace</span>
        </div>
        <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
          Welcome to ResearchShastra
        </h1>
        <p className="mt-1 text-sm text-muted-foreground leading-relaxed max-w-2xl">
          Grounded academic research backed by source passages, page references, and multi-agent evidence synthesis.
        </p>
      </div>

      <div className="flex items-center gap-1.5 self-start sm:self-auto rounded-md border border-border bg-card px-3 py-1.5 text-xs text-muted-foreground shadow-sm">
        <Calendar className="h-3.5 w-3.5" />
        <span>{today}</span>
      </div>
    </div>
  );
}

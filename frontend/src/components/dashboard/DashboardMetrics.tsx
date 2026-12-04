"use client";

import Link from "next/link";
import {
  FileText,
  Activity,
  StickyNote,
  FolderArchive,
  ArrowUpRight,
} from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import type { WorkspaceStats } from "@/types/api";

interface DashboardMetricsProps {
  stats: WorkspaceStats;
  loading?: boolean;
}

export function DashboardMetrics({
  stats,
  loading = false,
}: DashboardMetricsProps) {
  const metrics = [
    {
      label: "Papers in Library",
      value: stats.paperCount,
      icon: FileText,
      description: "Indexed and ready for inquiry",
      href: "/library",
      highlight: true,
    },
    {
      label: "Research Runs",
      value: stats.runCount,
      icon: Activity,
      description: "Synthesized multi-stage runs",
      href: "/research",
      highlight: false,
    },
    {
      label: "Saved Notes",
      value: stats.noteCount,
      icon: StickyNote,
      description: "Contextual academic notes",
      href: "#notes",
      highlight: false,
    },
    {
      label: "Collections",
      value: stats.collectionCount,
      icon: FolderArchive,
      description: "Organized paper groupings",
      href: "#collections",
      highlight: false,
    },
  ];

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {metrics.map((m) => {
        const Icon = m.icon;
        const isInteractive = m.href.startsWith("/");

        const content = (
          <Card
            className={`border-border bg-card transition-all hover:border-border/80 ${
              isInteractive ? "hover:shadow-sm group cursor-pointer" : ""
            }`}
          >
            <CardContent className="p-4 sm:p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
                  {m.label}
                </span>
                <div className="flex h-8 w-8 items-center justify-center rounded-md border border-border/80 bg-muted/40 text-muted-foreground group-hover:text-primary transition-colors">
                  <Icon className="h-4 w-4" />
                </div>
              </div>

              <div className="mt-3 flex items-baseline justify-between">
                <span className="text-2xl font-bold tracking-tight text-foreground">
                  {loading ? (
                    <span className="inline-block h-7 w-10 animate-pulse rounded bg-muted" />
                  ) : (
                    m.value
                  )}
                </span>
                {isInteractive && (
                  <ArrowUpRight className="h-3.5 w-3.5 text-muted-foreground/60 opacity-0 group-hover:opacity-100 transition-opacity" />
                )}
              </div>

              <p className="mt-1 text-xs text-muted-foreground">
                {m.description}
              </p>
            </CardContent>
          </Card>
        );

        if (isInteractive) {
          return (
            <Link key={m.label} href={m.href} className="block">
              {content}
            </Link>
          );
        }

        return <div key={m.label}>{content}</div>;
      })}
    </div>
  );
}

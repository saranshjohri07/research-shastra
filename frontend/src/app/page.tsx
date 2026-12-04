"use client";

import { useEffect, useState } from "react";
import { DashboardWelcome } from "@/components/dashboard/DashboardWelcome";
import { DashboardMetrics } from "@/components/dashboard/DashboardMetrics";
import { ResearchQuestionInput } from "@/components/dashboard/ResearchQuestionInput";
import { LibraryPreview } from "@/components/dashboard/LibraryPreview";
import { RecentActivityList } from "@/components/dashboard/RecentActivityList";
import { listPapers, listResearchRuns, getWorkspaceStats } from "@/lib/api";
import type { Paper, ResearchRunSummary, WorkspaceStats } from "@/types/api";

export default function DashboardPage() {
  const [papers, setPapers] = useState<Paper[]>([]);
  const [runs, setRuns] = useState<ResearchRunSummary[]>([]);
  const [stats, setStats] = useState<WorkspaceStats>({
    paperCount: 0,
    runCount: 0,
    noteCount: 0,
    collectionCount: 0,
  });
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadDashboardData() {
      setLoading(true);
      try {
        const [papersData, runsData, statsData] = await Promise.allSettled([
          listPapers(),
          listResearchRuns(10),
          getWorkspaceStats(),
        ]);

        if (papersData.status === "fulfilled") {
          setPapers(papersData.value);
        }
        if (runsData.status === "fulfilled") {
          setRuns(runsData.value);
        }
        if (statsData.status === "fulfilled") {
          setStats(statsData.value);
        }
      } catch (err) {
        // Handled gracefully with fallback defaults
      } finally {
        setLoading(false);
      }
    }

    loadDashboardData();
  }, []);

  return (
    <div className="space-y-6 sm:space-y-8">
      {/* 1. Academic Header */}
      <DashboardWelcome />

      {/* 2. Workspace Key Metrics */}
      <DashboardMetrics stats={stats} loading={loading} />

      {/* 3. Global Research Question Input with Suggested Prompts */}
      <ResearchQuestionInput papers={papers} loading={loading} />

      {/* 4. Bottom Grid: Library Preview & Recent Activity */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <LibraryPreview papers={papers} loading={loading} />
        <RecentActivityList runs={runs} loading={loading} />
      </div>
    </div>
  );
}

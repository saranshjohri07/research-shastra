"use client";

import { useEffect, useState } from "react";
import { AppSidebar } from "./AppSidebar";
import { WorkspaceHeader } from "./WorkspaceHeader";
import { checkHealth } from "@/lib/api";

interface AppShellProps {
  children: React.ReactNode;
}

export function AppShell({ children }: AppShellProps) {
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null);

  useEffect(() => {
    checkHealth()
      .then(() => setBackendOnline(true))
      .catch(() => setBackendOnline(false));
  }, []);

  return (
    <div className="min-h-screen bg-background text-foreground antialiased">
      {/* Fixed Left Sidebar */}
      <AppSidebar backendOnline={backendOnline} />

      {/* Main Workspace Area (offset by sidebar width 16rem / 64) */}
      <div className="flex flex-1 flex-col pl-64">
        {/* Top Workspace Header */}
        <WorkspaceHeader backendOnline={backendOnline} />

        {/* Workspace Canvas */}
        <main className="flex-1 p-6 md:p-8 max-w-7xl w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}

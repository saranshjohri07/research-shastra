"use client";

import { useState } from "react";
import {
  Search,
  Upload,
  CheckCircle2,
  AlertCircle,
  Sparkles,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { UploadDropzone } from "@/components/UploadDropzone";
import type { UploadPaperResponse } from "@/types/api";

interface WorkspaceHeaderProps {
  backendOnline?: boolean | null;
  onPaperUploaded?: (paper: UploadPaperResponse) => void;
}

export function WorkspaceHeader({
  backendOnline = null,
  onPaperUploaded,
}: WorkspaceHeaderProps) {
  const [uploadDialogOpen, setUploadDialogOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");

  function handleUploadSuccess(paper: UploadPaperResponse) {
    setUploadDialogOpen(false);
    onPaperUploaded?.(paper);
  }

  return (
    <header className="sticky top-0 z-20 flex h-16 w-full items-center justify-between border-b border-border bg-background/95 px-6 backdrop-blur">
      {/* Left: Context / Title */}
      <div className="flex items-center gap-3">
        <div className="flex items-center gap-2">
          <span className="text-sm font-semibold text-foreground">
            Academic Research Workspace
          </span>
          <span className="rounded bg-muted px-2 py-0.5 text-[11px] font-medium text-muted-foreground">
            v2.0
          </span>
        </div>
      </div>

      {/* Middle: Global Search */}
      <div className="flex flex-1 max-w-md mx-6">
        <div className="relative w-full">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground pointer-events-none" />
          <input
            type="text"
            placeholder="Search papers, evidence, notes... (Ctrl+K)"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full rounded-md border border-input bg-card py-1.5 pl-9 pr-14 text-xs text-foreground placeholder:text-muted-foreground/70 focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary transition-all"
          />
          <kbd className="absolute right-2.5 top-1/2 -translate-y-1/2 pointer-events-none rounded border border-border bg-muted px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground">
            Ctrl+K
          </kbd>
        </div>
      </div>

      {/* Right: Actions & Connectivity */}
      <div className="flex items-center gap-3">
        {backendOnline === true && (
          <div className="flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-700">
            <CheckCircle2 className="h-3 w-3 text-emerald-600" />
            <span className="hidden sm:inline">Connected</span>
          </div>
        )}
        {backendOnline === false && (
          <div className="flex items-center gap-1.5 rounded-full border border-rose-200 bg-rose-50 px-2.5 py-1 text-xs font-medium text-rose-700">
            <AlertCircle className="h-3 w-3 text-rose-600" />
            <span className="hidden sm:inline">Offline</span>
          </div>
        )}

        {/* Upload Paper Modal Action */}
        <Dialog open={uploadDialogOpen} onOpenChange={setUploadDialogOpen}>
          <DialogTrigger asChild>
            <Button size="sm" className="h-8 gap-1.5 text-xs shadow-sm">
              <Upload className="h-3.5 w-3.5" />
              <span>Upload Paper</span>
            </Button>
          </DialogTrigger>
          <DialogContent className="sm:max-w-md">
            <DialogHeader>
              <DialogTitle>Upload Research Paper</DialogTitle>
              <DialogDescription>
                Add a PDF paper. It will be extracted, chunked, and indexed
                automatically for grounded research.
              </DialogDescription>
            </DialogHeader>
            <div className="pt-2">
              <UploadDropzone onSuccess={handleUploadSuccess} />
            </div>
          </DialogContent>
        </Dialog>
      </div>
    </header>
  );
}

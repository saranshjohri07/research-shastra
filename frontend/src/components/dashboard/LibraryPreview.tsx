"use client";

import Link from "next/link";
import { ArrowRight, BookOpen, Library, Upload } from "lucide-react";
import { Button } from "@/components/ui/button";
import { PaperCard } from "@/components/PaperCard";
import { Spinner } from "@/components/ui/spinner";
import type { Paper } from "@/types/api";

interface LibraryPreviewProps {
  papers: Paper[];
  loading?: boolean;
  onUploadClick?: () => void;
}

export function LibraryPreview({
  papers,
  loading = false,
  onUploadClick,
}: LibraryPreviewProps) {
  const displayPapers = papers.slice(0, 3);

  return (
    <div className="rounded-xl border border-border bg-card p-5 sm:p-6 shadow-sm space-y-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Library className="h-4 w-4 text-primary" />
          <h2 className="text-base font-semibold text-foreground">
            Paper Library Preview
          </h2>
          <span className="rounded bg-muted px-2 py-0.5 text-xs text-muted-foreground font-medium">
            {papers.length} {papers.length === 1 ? "paper" : "papers"}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <Button asChild variant="ghost" size="sm" className="h-8 text-xs">
            <Link href="/library">
              <span>View all</span>
              <ArrowRight className="ml-1 h-3.5 w-3.5" />
            </Link>
          </Button>
        </div>
      </div>

      {loading && (
        <div className="flex items-center justify-center py-10 text-sm text-muted-foreground">
          <Spinner size="sm" className="mr-2" />
          Loading library…
        </div>
      )}

      {!loading && papers.length === 0 && (
        <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-border py-10 text-center">
          <div className="flex h-10 w-10 items-center justify-center rounded-full bg-muted">
            <BookOpen className="h-5 w-5 text-muted-foreground" />
          </div>
          <h3 className="mt-3 text-sm font-semibold text-foreground">
            No papers in library yet
          </h3>
          <p className="mt-1 text-xs text-muted-foreground max-w-sm">
            Add your research papers in PDF format. Each paper is automatically parsed and indexed for grounded evidence.
          </p>
          <Button
            asChild
            size="sm"
            className="mt-4 gap-1.5 h-8 text-xs"
          >
            <Link href="/library">
              <Upload className="h-3.5 w-3.5" />
              Upload your first paper
            </Link>
          </Button>
        </div>
      )}

      {!loading && displayPapers.length > 0 && (
        <div className="space-y-3">
          {displayPapers.map((paper) => (
            <Link
              key={paper.id}
              href={`/research?paper_id=${paper.id}&title=${encodeURIComponent(
                paper.title,
              )}`}
              className="block group"
            >
              <PaperCard paper={paper} />
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

"use client";

import { useState } from "react";
import {
  Send,
  FileText,
  Square,
  CheckSquare,
  Sparkles,
  StopCircle,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import type { Paper } from "@/types/api";

interface ResearchComposerProps {
  papers: Paper[];
  selectedPaperIds: string[];
  onTogglePaper: (paperId: string) => void;
  onSelectAllPapers: () => void;
  onSubmit: (question: string) => void;
  onCancel?: () => void;
  isStreaming?: boolean;
  disabled?: boolean;
}

export function ResearchComposer({
  papers,
  selectedPaperIds,
  onTogglePaper,
  onSelectAllPapers,
  onSubmit,
  onCancel,
  isStreaming = false,
  disabled = false,
}: ResearchComposerProps) {
  const [question, setQuestion] = useState("");

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!question.trim() || isStreaming || disabled) return;
    const q = question.trim();
    setQuestion("");
    onSubmit(q);
  }

  const hasPapers = papers.length > 0;
  const isAllSelected = papers.length > 0 && selectedPaperIds.length === papers.length;

  return (
    <div className="sticky bottom-0 z-10 border-t border-border bg-background/95 pb-4 pt-3 backdrop-blur shadow-lg">
      <div className="space-y-2.5">
        {/* Multi-Paper Scope Selector Bar */}
        {hasPapers && (
          <div className="flex flex-wrap items-center gap-1.5 px-1">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground mr-1">
              Scope:
            </span>

            <button
              type="button"
              onClick={onSelectAllPapers}
              className="inline-flex items-center gap-1 rounded-full border border-border/80 bg-muted/40 px-2.5 py-0.5 text-xs text-muted-foreground hover:bg-muted hover:text-foreground transition-colors"
            >
              {isAllSelected ? (
                <CheckSquare className="h-3 w-3 text-primary" />
              ) : (
                <Square className="h-3 w-3" />
              )}
              <span>All Papers ({papers.length})</span>
            </button>

            {papers.map((paper) => {
              const isSelected = selectedPaperIds.includes(paper.id);
              return (
                <button
                  key={paper.id}
                  type="button"
                  onClick={() => onTogglePaper(paper.id)}
                  className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs transition-colors max-w-[220px] truncate ${
                    isSelected
                      ? "border-primary/40 bg-primary/10 text-primary font-medium"
                      : "border-border/80 bg-card text-muted-foreground hover:border-primary/30 hover:text-foreground"
                  }`}
                  title={paper.title}
                >
                  <FileText className="h-3 w-3 shrink-0" />
                  <span className="truncate">{paper.title}</span>
                </button>
              );
            })}
          </div>
        )}

        {/* Question Textarea & Controls */}
        <form onSubmit={handleSubmit} className="relative">
          <Textarea
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder={
              !hasPapers
                ? "Upload papers in the Library before asking research questions..."
                : selectedPaperIds.length === 0
                ? "Select at least one paper above to begin research..."
                : isStreaming
                ? "Synthesizing research run... you can cancel anytime"
                : "Ask a grounded academic research question across selected papers... (Ctrl+Enter to send)"
            }
            rows={2}
            disabled={!hasPapers || selectedPaperIds.length === 0 || disabled || isStreaming}
            className="resize-none pr-28 text-xs leading-relaxed bg-card shadow-sm"
            onKeyDown={(e) => {
              if (e.key === "Enter" && (e.ctrlKey || e.metaKey) && question.trim()) {
                handleSubmit(e);
              }
            }}
          />

          <div className="absolute right-2.5 bottom-2.5 flex items-center gap-2">
            {isStreaming ? (
              <Button
                type="button"
                variant="destructive"
                size="sm"
                onClick={onCancel}
                className="h-7 gap-1 px-2.5 text-xs shadow-sm"
              >
                <StopCircle className="h-3.5 w-3.5" />
                <span>Cancel</span>
              </Button>
            ) : (
              <Button
                type="submit"
                size="sm"
                disabled={!question.trim() || selectedPaperIds.length === 0 || disabled}
                className="h-7 gap-1.5 px-3 text-xs shadow-sm"
              >
                <span>Ask</span>
                <Send className="h-3 w-3" />
              </Button>
            )}
          </div>
        </form>

        <div className="flex items-center justify-between px-1 text-[11px] text-muted-foreground">
          <span>
            {selectedPaperIds.length} paper{selectedPaperIds.length !== 1 ? "s" : ""} selected for synthesis
          </span>
          <span>Ctrl+Enter to send</span>
        </div>
      </div>
    </div>
  );
}

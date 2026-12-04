"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, FileText, Send, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { SuggestedPrompts } from "./SuggestedPrompts";
import type { Paper } from "@/types/api";

interface ResearchQuestionInputProps {
  papers: Paper[];
  loading?: boolean;
}

export function ResearchQuestionInput({
  papers,
  loading = false,
}: ResearchQuestionInputProps) {
  const router = useRouter();
  const [question, setQuestion] = useState("");
  const [selectedPaperId, setSelectedPaperId] = useState<string>(
    papers[0]?.id || "",
  );

  // Sync selected paper if initially empty and papers load
  if (!selectedPaperId && papers.length > 0) {
    setSelectedPaperId(papers[0].id);
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!question.trim()) return;

    const paper = papers.find((p) => p.id === selectedPaperId) || papers[0];
    if (paper) {
      router.push(
        `/research?paper_id=${paper.id}&title=${encodeURIComponent(
          paper.title,
        )}&question=${encodeURIComponent(question.trim())}`,
      );
    } else {
      router.push(`/research?question=${encodeURIComponent(question.trim())}`);
    }
  }

  const hasPapers = papers.length > 0;

  return (
    <div className="rounded-xl border border-border bg-card p-5 sm:p-6 shadow-sm space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-foreground">
            Formulate a Research Question
          </h2>
          <p className="text-xs text-muted-foreground mt-0.5">
            Query across indexed papers with verifiable citations and grounded evidence.
          </p>
        </div>

        {hasPapers && (
          <div className="flex items-center gap-2">
            <span className="text-xs text-muted-foreground font-medium whitespace-nowrap">
              Target paper:
            </span>
            <select
              value={selectedPaperId}
              onChange={(e) => setSelectedPaperId(e.target.value)}
              className="rounded-md border border-input bg-background px-2.5 py-1 text-xs text-foreground focus:border-primary focus:outline-none focus:ring-1 focus:ring-primary max-w-[220px] truncate"
            >
              {papers.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.title}
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      <form onSubmit={handleSubmit} className="space-y-3">
        <div className="relative">
          <Textarea
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder={
              hasPapers
                ? "Enter your academic research question, hypothesis, or inquiry..."
                : "Upload a paper in the library first to begin answering questions..."
            }
            disabled={!hasPapers && !loading}
            rows={3}
            className="resize-none text-sm leading-relaxed pr-24 bg-background"
            onKeyDown={(e) => {
              if (e.key === "Enter" && (e.ctrlKey || e.metaKey) && question.trim()) {
                handleSubmit(e);
              }
            }}
          />

          <div className="absolute right-3 bottom-3 flex items-center gap-2">
            <Button
              type="submit"
              size="sm"
              disabled={!question.trim() || (!hasPapers && !loading)}
              className="gap-1.5 shadow-sm h-8 px-3 text-xs"
            >
              <span>Begin Research</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Button>
          </div>
        </div>

        <div className="flex items-center justify-between text-[11px] text-muted-foreground">
          <span>Ctrl+Enter to submit</span>
          <span>{question.length}/2000</span>
        </div>
      </form>

      <div className="border-t border-border/80 pt-3">
        <SuggestedPrompts onSelectPrompt={(p) => setQuestion(p)} />
      </div>
    </div>
  );
}

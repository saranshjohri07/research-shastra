"use client";

import { Sparkles } from "lucide-react";

interface SuggestedPromptsProps {
  onSelectPrompt: (prompt: string) => void;
}

const DEFAULT_PROMPTS = [
  "What is the primary contribution and hypothesis of this paper?",
  "What benchmark datasets and evaluation metrics were utilized?",
  "What are the main baseline comparisons and ablation results?",
  "Does the paper mention any stated computational limitations or caveats?",
];

export function SuggestedPrompts({ onSelectPrompt }: SuggestedPromptsProps) {
  return (
    <div className="space-y-2">
      <div className="flex items-center gap-1.5 text-xs font-medium text-muted-foreground">
        <Sparkles className="h-3 w-3 text-primary" />
        <span>Suggested research prompts:</span>
      </div>
      <div className="flex flex-wrap gap-2">
        {DEFAULT_PROMPTS.map((prompt) => (
          <button
            key={prompt}
            type="button"
            onClick={() => onSelectPrompt(prompt)}
            className="rounded-full border border-border bg-muted/30 px-3 py-1 text-xs text-foreground/80 hover:bg-muted hover:border-primary/40 hover:text-foreground transition-colors text-left"
          >
            {prompt}
          </button>
        ))}
      </div>
    </div>
  );
}

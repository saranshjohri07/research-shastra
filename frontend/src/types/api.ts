// ─────────────────────────────────────────────────────────────
// Types derived directly from the F3 backend Pydantic schemas.
// Keep these in sync with:
//   backend/app/schemas/papers.py
//   backend/app/schemas/research.py
// ─────────────────────────────────────────────────────────────

// ── GET /papers ──────────────────────────────────────────────

export interface Paper {
  id: string;
  title: string;
  filename: string;
  page_count: number | null;
  created_at: string; // ISO 8601 UTC string from the backend
}

// ── POST /papers/upload ───────────────────────────────────────

export interface UploadPaperResponse {
  id: string;
  title: string;
  filename: string;
  page_count: number | null;
  chunk_count: number;
  indexing_status: string; // always "complete" on success
  file_path: string;
}

// ── POST /research/query ──────────────────────────────────────

export interface ResearchQueryRequest {
  paper_id: string;
  question: string;
  top_k?: number; // 1–10, default 5
}

export interface EvidenceItem {
  evidence_id: string;   // "E1", "E2", …
  chunk_id: string;
  paper_id: string;
  chunk_index: number;
  page_start: number | null;
  page_end: number | null;
  section: string | null;
  title: string;
  filename: string;
  similarity: number;    // cosine similarity 0–1
  text: string;          // raw passage text
}

export interface CitationItem {
  evidence_id: string;   // matches evidence[].evidence_id
  chunk_id: string;
  paper_id: string;
  title: string;
  filename: string;
  page_start: number | null;
  page_end: number | null;
  section: string | null;
}

export interface ResearchQueryResponse {
  question: string;
  answerable: boolean;
  answer: string | null;
  abstention_reason: string | null;
  citations: CitationItem[];
  evidence: EvidenceItem[];
}

// ── GET /health ───────────────────────────────────────────────

export interface HealthResponse {
  status: string; // "ok"
}

// ── Shared API error shape ────────────────────────────────────

export interface ApiError {
  detail: string | { msg: string; type: string }[];
}

// ── GET /research/runs ────────────────────────────────────────

export type ResearchRunStatus =
  | "pending"
  | "running"
  | "completed"
  | "abstained"
  | "failed"
  | "flagged"
  | "awaiting_review";

export interface ResearchRunSummary {
  research_run_id: string;
  question: string;
  status: ResearchRunStatus;
  answer: string | null;
  answerable: boolean | null;
  thread_id: string | null;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
}

// ── GET /notes ────────────────────────────────────────────────

export interface NoteResponse {
  id: string;
  content: string;
  paper_id: string | null;
  chunk_id: string | null;
  conversation_id: string | null;
  research_run_id: string | null;
  created_at: string;
  updated_at: string;
}

// ── Dashboard Aggregates ──────────────────────────────────────

export interface WorkspaceStats {
  paperCount: number;
  runCount: number;
  noteCount: number;
  collectionCount: number;
}

// ── LangGraph Research Execution & Trace ──────────────────────

export type WorkflowStageKey =
  | "planner"
  | "retriever"
  | "evidence_gatherer"
  | "human_checkpoint"
  | "reasoner"
  | "citation_agent"
  | "validator";

export type WorkflowStageState =
  | "pending"
  | "running"
  | "completed"
  | "interrupted"
  | "failed"
  | "abstained"
  | "flagged";

export interface TraceEventItem {
  research_run_id: string;
  thread_id?: string;
  sequence: number;
  stage: string;
  status: string;
  timestamp: string;
  message: string;
  metadata?: Record<string, unknown>;
}

export interface GraphResearchRequest {
  paper_ids: string[];
  question: string;
  top_k?: number;
}

export interface ValidationResult {
  supported?: boolean;
  claims_count?: number;
  verified_claims_count?: number;
  score?: number;
  details?: string;
  [key: string]: unknown;
}

export interface GraphResearchResponse {
  research_run_id: string;
  question: string;
  thread_id: string;
  paper_ids: string[];
  top_k: number;
  query_type?: string | null;
  sub_questions?: string[];
  retrieval_plan?: Record<string, unknown> | null;
  retrieved_chunks?: EvidenceItem[];
  selected_evidence?: EvidenceItem[];
  confidence?: number | null;
  user_decision?: "continue" | "flag" | null;
  draft_answer?: string | null;
  answerable?: boolean | null;
  abstention_reason?: string | null;
  citations?: CitationItem[];
  validation?: ValidationResult | null;
  trace?: TraceEventItem[];
  interrupts?: Array<{
    type?: string;
    question?: string;
    evidence?: EvidenceItem[];
    [key: string]: unknown;
  }>;
  status: ResearchRunStatus;
  error?: string | null;
}

// ── Conversational Research Chat Message Model ────────────────

export interface ChatMessageItem {
  id: string;
  role: "user" | "assistant";
  content?: string;
  timestamp: string;
  // User turn metadata:
  selectedPapers?: Paper[];
  // Assistant turn metadata:
  researchRunId?: string;
  threadId?: string;
  runStatus?: ResearchRunStatus;
  stagesState?: Record<WorkflowStageKey, WorkflowStageState>;
  activeStage?: WorkflowStageKey | null;
  traceEvents?: TraceEventItem[];
  result?: GraphResearchResponse | null;
  isStreaming?: boolean;
  error?: string | null;
}

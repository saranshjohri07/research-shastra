# ResearchShastra — Consolidated Completion Plan

**Version:** Consolidated (incorporating Research Chat persistence, query rewriting, and audit findings)  
**Date:** 2026-12-11  
**Sources:** RESEARCHSHASTRA-FINAL-COMPLETION-PLAN-(SECTIONS-+-PHASES).md, ResearchShastra_Final_Completion_Learning_and_Build_Plan(1).pdf, response_format.md, RESEARCH_CHAT_ADDENDUM.md, AUDIT_REPORT.md

---

## PRIMARY OBJECTIVE

- Complete the existing ResearchShastra codebase end-to-end while learning the technologies actually used.
- This is not a basic chat-with-PDF app. Users upload papers, ask research questions, get answers supported by evidence, inspect citations and understand how the system reached its answer.
- Build on existing work. Do not restart or replace the architecture. V2 is the baseline.
- Working principle: learn the concept, inspect the existing implementation, build or improve, test, explain, document, commit.
- Execution is milestone-based. No fixed dates. A phase is complete when its acceptance criteria are demonstrated.

## CORE WORKFLOW

- Question → Evidence → Answer → Citation → Validation → Proof.
- Every answer is grounded in retrieved material and traceable to its source paper, page and passage.

## ARCHITECTURE RULES

- PostgreSQL stores relational application and workflow records. ChromaDB stores vectors and retrieval metadata. Do not replace one with the other.
- Confirm the current database and checkpointer configuration before changing anything.
- Design `user_id` ownership into the data model when persistence is built (Phase 6). Do not build global or shared history now and retrofit user isolation later.

## SCOPE

- **In scope:** API and backend, authentication and ownership, PostgreSQL, ingestion, BGE embeddings, dense + BM25 + hybrid + reranking, seven-stage LangGraph, grounded generation, citation validation, abstention, persistence, user-specific conversation history, all nine sections, evaluation, observability, production, documentation.
- **Deferred to a future project** (keep existing code, mark as deferred, exclude from acceptance): toxicity eval, leakage eval, scope-drift eval, advanced guardrail layers, safety filters around agent/tool actions, safety dashboards. Never claim comprehensive safety hardening.
- Deferring does not reduce core platform value or block deployment. Auth, access control, input validation, rate limits and reliability are still required.
- **Quality gates in scope:**
  - Evidence relevance
  - Evidence sufficiency
  - Groundedness
  - Citation correctness
  - Claim support
  - Abstention accuracy
  - State and output validation
  - Persistence and recovery

---

## RESEARCH CHAT AND HISTORY REQUIREMENT (Integrated Across Phases)

ResearchShastra must support **isolated, user-specific, persistent research conversations**. Each user can create multiple conversations, with automatically generated descriptive titles. A conversation preserves its messages, selected paper context, research runs, answers, evidence, citations and associated traces. Users can revisit conversations through History and continue from where they left off. Conversations may involve a single paper, multiple selected papers or the user's broader library. All records must maintain user ownership and must never be exposed across accounts.

### Detailed Requirements

1. **Each user gets their own research workspace**
   - Every user has a unique `user_id`.
   - All conversations, messages, uploaded papers, research runs, evidence, citations, traces and notes are associated with that user.
   - Histories are isolated. One user must never see another user's conversations or research records.

2. **History contains conversations, not disconnected questions**
   - A history entry is a conversation, shown with its title, paper count, message count and last-updated time (e.g., "Understanding Hybrid RAG Architectures, 3 papers, 8 messages, updated today").
   - Clicking a history entry reopens that exact conversation with its previous messages, answers, citations, paper context and associated research runs.
   - It must not start a new chat or lose the previous context. The user can continue from where they left off.

3. **A conversation can involve one paper, multiple papers, or the library**
   - Single-paper research: questions about one uploaded paper.
   - Multi-paper research: comparing or connecting several selected papers.
   - Library-wide research: questions across the user's available paper collection.
   - **Store both concepts separately:** the papers selected for the conversation, and the papers actually retrieved and used for each answer. They are not necessarily identical.
   - Preserve the actual evidence and citations used for each answer.

4. **Automatic conversation titles**
   - Each conversation gets a meaningful generated title, like ChatGPT and other assistants.
   - Example: first message "Explain how RRF works in hybrid retrieval." gives the title "Understanding Reciprocal Rank Fusion".
   - The title is generated from the first question or exchange by a lightweight title-generation step.
   - Users can rename conversations later.

5. **Data model and identity rules**
   - Conceptual relationship:
     ```
     User
      - Papers
      - Conversations
         - Messages
            - Research Runs
               - Evidence
               - Citations
               - Agent Traces
         - Conversation Metadata
      - Notes
     ```
   - A `LangGraph thread_id`, a `conversation_id` and a `research_run_id` are **not interchangeable**.
   - A conversation contains many messages. Each research request creates its own run and trace.

6. **Where it is implemented across phases**
   - **Phase 1:** Add user ownership and conversation structure to the audit checklist.
   - **Phase 3:** Query rewriting for follow-up questions (conversation-aware retrieval).
   - **Phase 5:** LangGraph workflow gets proper thread and run identity and state handling; conversation-aware Planner/Reasoner.
   - **Phase 6:** Store conversations, messages, user ownership, runs, evidence, citations and traces in PostgreSQL. History is recoverable after restart.
   - **Phase 7:** Build the History interface and integrate it with Research Chat. Reopen and continue previous conversations.
   - **Phase 9:** Verify authentication, ownership, access isolation and production security end to end.

---

## PART A: THE NINE PLATFORM SECTIONS

### 1. Dashboard
- Overview of papers, research activity, recent runs and system usage.
- UI in Phase 7, usage figures from Phase 8.

### 2. Library
- Upload, manage, search and organize papers.
- Ingestion backend verified in Phase 2, UI in Phase 7.

### 3. Research Chat (Primary Interface)
- Conversational research assistant over the user's papers, like Claude or ChatGPT.
- Streaming replies (SSE) in a conversation thread with saved history.
- Each chat is a persistent, user-owned conversation with an automatically generated title that the user can rename.
- A conversation can use a single paper, multiple selected papers or the whole library, and the selected papers are saved with it.
- While generating, concise live progress: Planning, Retrieving relevant passages, Selecting evidence, Reasoning over evidence, Validating citations.
- When done, progress collapses into one line ("Worked for Xs, N steps") that expands on click.
- Inline citations open the exact PDF page and passage in the Paper Viewer.
- Evidence and Sources panels have independent open/close controls.
- No blocking Continue/Flag. Optional "Flag this answer" after the reply.
- If evidence is insufficient, explain the limitation or abstain. Never invent an answer.
- Backend in Phases 5-6, UI in Phase 7.

### 4. Evidence Review
- Inspect retrieved and selected evidence behind an answer.
- Evidence selection built in Phases 3 and 5, UI in Phase 7.

### 5. Agent Trace
- Stage-by-stage execution, decisions, timings and outputs. All detailed internal info lives here, not in the chat.
- Traces stored in Phase 6, UI in Phase 7.

### 6. Paper Viewer
- Open a cited PDF at the exact page and passage.
- Built in Phase 7.

### 7. History
- User-specific, session-based research history. Each user sees only their own conversations.
- Lists conversations with title, paper count, message count and last-updated time.
- Clicking an entry reopens the exact conversation with its messages, answers, citations, paper context and research runs, and the user can continue it.
- Conversation titles are auto-generated and can be renamed.
- Storage with user ownership in Phase 6, UI in Phase 7, access isolation verified in Phase 9.

### 8. Notes
- Save findings with their source references.
- Notes belong to the user who created them.
- Built in Phase 7.

### 9. Evaluation
- Retrieval quality, answer quality, citation correctness, latency, tokens, cost, failure rate. Real runs labelled separately from test runs.
- Metrics produced in Phase 4, section built in Phase 8.

---

## SEVEN-STAGE AGENT WORKFLOW (LangGraph orchestrates; it is not an extra agent)

1. **Planner:** understand the question, identify its type, create a research plan when needed. LLM-assisted.
2. **Retriever:** retrieve candidate passages. Retrieval services.
3. **Evidence Gatherer:** rank, assess and select the strongest evidence. Mostly code and ranking models.
4. **Human Checkpoint:** backend evidence-review logic for weak evidence. Backend workflow logic. Never waits for the user.
5. **Reasoner:** generate an answer grounded in selected evidence. LLM.
6. **Citation Agent:** map claims to supporting evidence and source locations. LLM-assisted structured mapping.
7. **Validator:** check evidence references, citation mapping, structure and answerability. Deterministic Python.

### Checkpoint Rules
- Remove Continue/Flag from the normal chat flow.
- Keep backend evidence-review logic.
- For weak evidence: continue with appropriately qualified evidence where justified, or abstain.
- Post-answer "Flag this answer" feedback is separate from the checkpoint.
- Preserve execution traces.
- A LangGraph interrupt that waits for the user is not part of the normal chat journey.

---

## PART B: THE 11 BUILD PHASES

### Phase 1: Repository and Architecture Audit
- **Sections:** none (audit).
- Verify branch, commit, working tree, frontend, backend, database, Chroma, migrations, retrieval services and the LangGraph implementation.
- Current state to preserve: on the main branch, synchronized with origin/main, working tree not clean (requirements.txt modified, ARCHITECTURE_AUDIT.md untracked). Keep both, do not discard or overwrite them.
- Identify actual implementations and any broken or duplicated components.
- Check whether the data model already has `user_id` ownership and a conversation, message and run structure.
- **Audit the two disconnected research paths** (Conversation API using Simple RAG vs. Frontend using LangGraph Multi-Agent) — see Audit Findings G1.
- **Verify conversation context handling** — current state has no conversation history passed to Planner/Reasoner (Audit Finding G2).
- **Verify multi-paper conversation support** — `add_message()` uses single `Conversation.paper_id`, ignores `conversation_papers` (Audit Finding G4).
- **Verify user ownership in data model** — currently missing `user_id` on core tables (Audit Finding G5).
- Report the actual existing flow end to end, from API and auth to testing, marking each part working, partial or missing.
- Do not change anything yet.
- **Exit:** verified implementation matrix, dependency map, and audit findings document.

### Phase 2: Existing RAG and Backend Baseline
- **Sections:** Library (backend).
- Reproduce the existing PDF upload-to-retrieval-to-answer path.
- Verify extraction, chunking, embeddings, Chroma indexing, citations and abstention.
- Start the basic evaluation harness here.
- Record latency and failures.
- **Exit:** working, reproducible baseline.

### Phase 3: Hybrid Retrieval, Reranking, and Query Rewriting
- **Sections:** Evidence Review (backend), Research Chat (backend - query rewriting).
- Add or complete BM25, dense retrieval, fusion (RRF or normalized scores), cross-encoder reranking (top 20 to top 5) and optional MMR, only where justified.
- **Add Query Rewriting for Conversation Context (NEW):**
  - Implement a lightweight query rewriting step that uses conversation history to resolve follow-up questions.
  - Input: current question + previous turns (questions, answers, citations, evidence).
  - Output: rewritten standalone question that captures the user's intent including anaphora resolution ("that paper", "the previous result", "explain the second point").
  - Placement: in the Retriever stage or as a pre-processing step before retrieval.
  - Model: small/fast LLM or deterministic rules for common patterns.
  - Evaluation: measure retrieval quality improvement on follow-up questions vs. raw questions.
- Measure retrieval quality and latency. Choose the configuration by measured results, not assumption.
- **Exit:** retrieval configuration chosen on measured metrics; query rewriting improves follow-up question retrieval.

### Phase 4: Evaluation and Benchmarking
- **Sections:** Evaluation (data).
- Build the gold dataset: 5-10 papers, 10-15 annotated answerable and unanswerable questions.
- **Include follow-up question pairs** in the dataset to evaluate conversation context handling.
- Retrieval: Recall@1/3/5/10, MRR, Precision@K, NDCG@K.
- Evidence: Evidence Precision/Recall/F1.
- Generation: faithfulness/groundedness, answer relevance, citation correctness, unsupported-claim rate, abstention accuracy.
- Oracle evidence tests to separate retrieval failures from generation failures.
- Operational: mean/P50/P95 latency, per-stage timing, tokens, LLM calls, estimated cost, throughput, failure rate.
- Save raw results with dataset, config, model and revision.
- Safety evals (toxicity, leakage, scope drift) are deferred.
- **Exit:** reproducible metrics with raw results stored.

### Phase 5: Seven-Stage LangGraph Workflow
- **Sections:** Research Chat (backend), Evidence Review, Agent Trace (data).
- Verify and optimize Planner, Retriever, Evidence Gatherer, backend checkpoint, Reasoner, Citation Agent and Validator.
- **Unify the Two Research Paths (Audit Finding G1):**
  - Make `POST /conversations/{id}/messages` invoke the LangGraph multi-agent workflow (not Simple RAG).
  - Single entry point for both conversational and single-turn research.
  - Persist LangGraph results to `ResearchRun` + `Message.response_snapshot`.
- **Conversation-Aware State (Audit Finding G2):**
  - Extend `ResearchState` with `conversation_id`, `previous_turns`, `conversation_paper_ids`.
  - Pass conversation history to Planner and Reasoner prompts for anaphora resolution.
- **Enforce state contracts.** Remove unnecessary LLM calls.
- **Give the workflow proper thread_id and run_id identity and state handling.** Keep `thread_id`, `conversation_id` and `run_id` distinct.
- **Fix Multi-Paper Conversation (Audit Finding G3/G4):**
  - Update `add_message()` to use all papers from `conversation_papers` (not just `Conversation.paper_id`).
  - Deprecate `Conversation.paper_id` (migration later).
- **Fix Message Index Race Condition (Audit Finding G6):**
  - Use `SELECT ... FOR UPDATE` on conversation row, or retry loop on `IntegrityError`.
- Check the actual output at every stage.
- **Exit:** reliable, justified agent workflow with conversation context support.

### Phase 6: Citation Validation, Persistence and Reliability
- **Sections:** Research Chat (backend), Agent Trace (storage), History (storage).
- Complete citation validation (claim-to-evidence mapping) and abstention.
- Implement the non-blocking backend checkpoint and optional post-answer feedback.
- PostgreSQL-backed persistence, run lifecycle states, trace storage.
- **Store users' conversations, messages, run records, evidence, citations and traces with `user_id` ownership built into the data model.**
- **Store the conversation's selected papers separately from the papers retrieved for each answer** (conversation_papers vs research_run_papers).
- Store conversation titles (auto-generated, renamable) and metadata.
- **Auto-generate conversation titles** from first question/exchange using lightweight title-generation step.
- History is recoverable after restart.
- **Conversation Recovery (Audit Finding G10):**
  - After LangGraph recovery, also update `Conversation.updated_at` and assistant `Message.response_snapshot`.
- Duplicate-request handling, failure recovery, restart tests.
- **Exit:** restart-safe research execution with user-owned, persistent conversation history.

### Phase 7: Full-Stack Application and Research Chat
- **Sections:** all nine, with Research Chat as the primary interface.
- Integrate Dashboard, Library, Research Chat, Evidence Review, Agent Trace, Paper Viewer, History, Notes and Evaluation.
- Implement the chat behaviour listed under Section 3: SSE progress, collapsed summary, inline citations, PDF passage navigation, evidence/source panels, feedback, loading/error/empty/abstention states.
- **Build the History Interface (Audit Findings G3, G8, G9):**
  - List the user's conversations with title, paper count, message count and last-updated time.
  - Reopen a conversation with its full context and continue it.
  - Rename conversations (PATCH `/conversations/{id}`).
  - Single-paper, multi-paper and library-wide paper selection in the chat.
  - Display conversation's selected papers in chat header; allow add/remove.
- **Wire ResearchView to Conversation API (Audit Finding G1, G4):**
  - Track `conversation_id` in URL (`/research?conversation_id=...`) or state.
  - On mount: if `conversation_id`, `GET /conversations/{id}` → hydrate `messages` from `response_snapshot`.
  - On send: `POST /conversations/{id}/messages` (or create first).
  - Display `AssistantMessageDetail` from snapshot (no re-fetch needed).
- **Add Retry for Failed Messages (Audit Finding G7):**
  - "Retry" button on failed message → re-POST same question.
- **Conversation API Client:**
  - Add `createConversation`, `listConversations`, `getConversation`, `addMessage`, `updateConversation`, `deleteConversation` to `frontend/src/lib/api.ts`.
- **Persist Scroll/State on Navigate:**
  - localStorage backup of `conversation_id` and draft input.
- Verify full browser journeys.
- **Exit:** fully functional application with persistent, user-owned Research Chat and History.

### Phase 8: Evaluation Dashboard and Observability
- **Sections:** Evaluation, Dashboard (usage).
- Store benchmark results. Show retrieval, answer, citation, latency, token, cost and failure metrics in the Evaluation and dashboard views.
- Per-run performance tracking tied to real application runs. Real usage labelled separately from test runs.
- **Include conversation-level metrics:** multi-turn quality, context resolution accuracy, follow-up retrieval improvement from query rewriting.
- **Exit:** measurable application performance shown in the platform.

### Phase 9: Production Testing and Deployment
- Docker and environment configuration, production PostgreSQL.
- Authentication and ownership, CORS, upload validation (type, size), rate limits.
- **Verify access isolation end to end:** one user can never see another user's conversations, papers, runs, citations, traces or notes.
- Health and readiness checks, deployment, smoke tests, production recovery tests, rollback.
- Advanced safety guardrails are explicitly deferred.
- **Exit:** publicly accessible, smoke-tested application.

### Phase 10: Documentation and Demonstration
- Architecture, API and setup documentation.
- Evaluation report with real metrics only.
- Screenshots and demo recording.
- Evidence-backed project results.
- **Exit:** professional project presentation.

### Phase 11: Technical Interview Preparation
- Explain the full system: RAG, retrieval, LangGraph, database, frontend/backend, evaluation, deployment, debugging, trade-offs.
- Project-focused mock interview with a gap report.
- **Exit:** independent technical explanation of the whole system.

---

## MILESTONES

1. **Understand and verify the existing system:** Phase 1.
2. **Complete the RAG engine:** Phases 2-4.
3. **Complete the AI workflow and backend reliability:** Phases 5-6.
4. **Build the complete application experience:** Phase 7.
5. **Make the platform measurable:** Phase 8.
6. **Production completion:** Phase 9.
7. **Present and defend the project:** Phases 10-11.

---

## DEPENDENCY RULES

- The eval harness starts in Phase 2, grows in Phase 3 and is formalized in Phase 4. Never optimize retrieval without measuring it.
- Backend acceptance in Phase 6 comes before full frontend integration in Phase 7.
- User ownership (`user_id`) is designed into the Phase 6 data model. Authentication is completed and hardened in Phase 9, but the data model supports it from the start.
- Do not rebuild ingestion, BGE or Chroma if they already work. Verify and improve only what evidence requires.
- Phase status labels: specified, implemented, tested, accepted, optimized, production-ready. They are not interchangeable.
- No metric may be reported unless it came from a real run of the eval suite. Do not invent numbers.
- **Query rewriting (Phase 3) must be evaluated on follow-up questions before Phase 5 integrates it into the workflow.**

---

## FINAL ACCEPTANCE

- Repository: correct branch, clean reviewed changes, reproducible setup.
- Ingestion, retrieval, reranking and evaluation verified with reproducible results.
- All seven stages run with valid state and expected outputs.
- Backend checkpoint works without blocking normal chat.
- Citations map to valid paper, page and passage. Insufficient-evidence questions are handled correctly.
- Runs, messages, traces and citations survive restart and can be recovered.
- **Each user has their own isolated, persistent conversation history. Reopening a conversation restores its messages, answers, citations, paper context and runs, and the user can continue it. Conversations have generated, renamable titles.**
- No user can access another user's conversations or records.
- All nine sections work and share consistent data. Research Chat streaming, progress, answers, citations, panels and feedback work.
- Backend, frontend, integration and browser tests pass. Application is deployed and smoke-tested.
- Documentation, demo and notes are complete.

## Final Test Journey

- Register/login, upload a paper, wait for ingestion, open Research Chat, ask a question, watch agent progress, get a grounded answer, click a citation, open the correct PDF passage, revisit the answer from History (reopening the same conversation), inspect its Agent Trace.
- Also verify the backend records, database persistence and recovery behind that journey.
- **Multi-turn test:** ask a follow-up referring to the previous answer ("explain the second point"), verify query rewriting resolves the reference, verify the answer uses conversation context, verify history shows both turns with correct citations.

---

## COMPLETION PRINCIPLE

- Do not stop at a partial feature, a green build or a demo-only path.
- If a real external blocker prevents deployment or an acceptance test, record it explicitly instead of claiming completion.

---

## CONSOLIDATION NOTES: CHANGES FROM SOURCE DOCUMENTS

### Changes Made to Original Plan

| Area | Original | Consolidated | Source |
|------|----------|--------------|--------|
| **Phase 3 Scope** | Hybrid retrieval and reranking only | Added **Query Rewriting for Conversation Context** as core deliverable | Audit Finding G2 + Research Chat Requirement |
| **Phase 5 Scope** | Seven-stage LangGraph workflow | Added **Unification of Two Research Paths**, **Conversation-Aware State**, **Multi-Paper Fix**, **Race Condition Fix** | Audit Findings G1, G2, G4, G6 |
| **Phase 6 Scope** | Citation validation, persistence | Added **User Ownership (`user_id`) in Data Model**, **Auto-Generated Conversation Titles**, **Conversation Recovery** | Research Chat Requirement + Audit Findings G5, G10 |
| **Phase 7 Scope** | Full-stack application | Added **History Interface Details**, **ResearchView→Conversation API Wiring**, **Retry Mechanism**, **Conversation API Client**, **Paper Scope Management UI**, **State Persistence** | Audit Findings G1, G3, G4, G7, G8, G9 + Research Chat Requirement |
| **Phase 8 Scope** | Evaluation dashboard | Added **Conversation-Level Metrics** (multi-turn quality, context resolution, follow-up retrieval) | Research Chat Requirement |
| **Phase 9 Scope** | Production testing | Added **End-to-End Access Isolation Verification** | Research Chat Requirement |
| **Final Acceptance** | General persistence | Added **Explicit Multi-Turn Conversation Test Journey** | Research Chat Requirement |
| **Data Model** | Not explicitly detailed | Added **Conversation Identity Rules** (thread_id ≠ conversation_id ≠ run_id) and **Separate Storage of Conversation Papers vs. Run Papers** | Research Chat Requirement + Audit Finding G4 |

### Conflicts Identified

| Conflict | Description | Resolution in Plan |
|----------|-------------|-------------------|
| **Two Research Paths** | Conversation API uses Simple RAG; Frontend uses LangGraph. They are disconnected. | Phase 5: Unify paths — Conversation API invokes LangGraph workflow. |
| **Conversation.paper_id vs conversation_papers** | Single FK (legacy) vs. many-to-many. `add_message()` uses only single FK. | Phase 5: Deprecate `Conversation.paper_id`, use `conversation_papers` exclusively. |
| **Missing user_id** | No ownership in data model; all data global. | Phase 6: Add `user_id` FK to all core tables as part of persistence work. |
| **No Query Rewriting** | Follow-up questions treated as independent; no anaphora resolution. | Phase 3: Add query rewriting step; evaluate on follow-up pairs. |
| **Frontend Doesn't Use Conversation API** | ResearchView calls `/research/graph/query/stream`, not `/conversations/{id}/messages`. | Phase 7: Wire ResearchView to Conversation API after backend unification. |
| **LangGraph Recovery ≠ Conversation Recovery** | Recovery updates ResearchRun but not Conversation/Message. | Phase 6: Extend recovery to update Conversation.updated_at and Message.response_snapshot. |

### Unverified Assumptions

| Assumption | Risk | Verification Needed |
|------------|------|---------------------|
| **Current ingestion, chunking, BGE embeddings, Chroma indexing work** | If broken, Phase 2 baseline fails | Phase 1 audit must verify end-to-end |
| **Groq API available and configured** | LLM calls fail without it | Phase 1: verify API keys and connectivity |
| **PostgreSQL + pgvector available** | Required for Phase 6 persistence | Phase 1: verify database setup |
| **LangGraph checkpointer (PostgresSaver) works** | Phase 5-6 recovery depends on it | Phase 1: verify checkpointer config |
| **Query rewriting improves follow-up retrieval** | Core assumption for Phase 3 | Phase 3: must measure on gold dataset follow-up pairs |
| **Auto-title generation from first question is sufficient** | May need first exchange (Q+A) for better titles | Phase 6: evaluate title quality, iterate if needed |
| **Single-threaded message insertion is acceptable** | Race condition fix may need SELECT FOR UPDATE | Phase 5: test concurrent add_message under load |
| **User authentication (JWT/session) can be added in Phase 9 without data migration** | If user_id added in Phase 6, auth must work with existing data | Phase 6: design user_id as nullable initially, backfill in Phase 9 |

---

## LEARNING TRACKER (Per response_format.md)

| Phase | Topic / Subtopic | Build ☐/☑ | Learn ☐/☑ | Notes |
|-------|------------------|-----------|-----------|-------|
| 1 | Repository audit, dependency map, two-path discovery | | | Source: Audit Report G1 |
| 1 | Data model inspection: user_id, conversation, message, run | | | Source: Audit Report G5 |
| 2 | PDF ingestion, chunking, BGE embeddings, Chroma | | | Baseline verification |
| 2 | Simple RAG pipeline: retrieve→context→generate→cite | | | Existing path |
| 3 | BM25, dense retrieval, RRF fusion | | | Retrieval improvement |
| 3 | Cross-encoder reranking (top-20→top-5) | | | Retrieval improvement |
| 3 | **Query rewriting for conversation context** | | | NEW: follow-up resolution |
| 3 | Evaluation of rewriting on follow-up pairs | | | Gold dataset extension |
| 4 | Gold dataset: 5-10 papers, 10-15 Qs + follow-ups | | | Includes conversation pairs |
| 4 | Retrieval metrics: Recall@K, MRR, NDCG@K | | | |
| 4 | Generation metrics: groundedness, citation correctness | | | |
| 4 | Operational metrics: latency, tokens, cost | | | |
| 5 | LangGraph 7 stages: Planner→Retriever→Evidence→Checkpoint→Reasoner→Citation→Validator | | | Core workflow |
| 5 | **Unify Conversation API + LangGraph** | | | Source: Audit G1 |
| 5 | **Conversation-aware ResearchState** | | | Source: Audit G2 |
| 5 | **Multi-paper conversation (conversation_papers)** | | | Source: Audit G4 |
| 5 | **Message index race condition fix** | | | Source: Audit G6 |
| 6 | Citation validation (claim→evidence mapping) | | | |
| 6 | Abstention logic | | | |
| 6 | **PostgreSQL persistence with user_id ownership** | | | Source: Research Chat Req + Audit G5 |
| 6 | **Conversation titles (auto-generated, renamable)** | | | Source: Research Chat Req |
| 6 | **Separate storage: conversation_papers vs research_run_papers** | | | Source: Research Chat Req |
| 6 | **Conversation recovery (update Conversation + Message)** | | | Source: Audit G10 |
| 7 | **History Sidebar: list, reopen, continue, rename** | | | Source: Audit G3, G8 |
| 7 | **ResearchView → Conversation API wiring** | | | Source: Audit G1, G4 |
| 7 | **Retry failed message** | | | Source: Audit G7 |
| 7 | **Conversation API client functions** | | | Source: Audit G4 |
| 7 | **Paper scope management UI** | | | Source: Audit G9 |
| 7 | **State persistence (localStorage)** | | | Source: Audit G3 |
| 8 | Evaluation dashboard: retrieval, answer, citation, latency | | | |
| 8 | **Conversation-level metrics** | | | Source: Research Chat Req |
| 9 | Docker, production PostgreSQL, env config | | | |
| 9 | Auth (JWT/session), ownership, CORS, rate limits | | | |
| 9 | **End-to-end access isolation test** | | | Source: Research Chat Req |
| 10 | Architecture, API, setup docs | | | |
| 10 | Evaluation report with real metrics | | | |
| 10 | Demo recording, screenshots | | | |
| 11 | Full system explanation, mock interview | | | |

---

## STATUS BLOCK

- **Where we are now:** Phase 1 (Repository and Architecture Audit) — need to verify the implementation matrix, confirm the two disconnected research paths, validate data model for user_id and conversation structure, and document all findings.
- **Remaining to BUILD:** Phases 1-11 complete (all phases have defined deliverables above).
- **Remaining to LEARN:** All topics in Learning Tracker above.
- **Next step:** Execute Phase 1 audit — verify branch state, inspect backend/frontend/database, confirm two research paths, check data model for user_id/conversation/message/run structure, produce verified implementation matrix.

---

*This consolidated plan preserves the original 11 phases and 9 sections while integrating the Research Chat persistence requirements, query rewriting for follow-up questions, and all critical audit findings. No application code or configuration has been modified.*

---

## Integration addendum following Phase 3 retrieval evaluation

These are planned requirements within the existing 11 phases and nine platform
sections. Keep the seven-stage LangGraph workflow. Candidate tools require
evaluation before adoption. This addendum does not change runtime defaults.

### Phase 4 — Evaluate document structure and evidence coverage

- Compare layout-aware PDF parsing with the existing extraction baseline.
  Evaluate Docling and PyMuPDF where appropriate. Test scanned documents,
  OCR accuracy and the effect of layout on citation boundaries.
- Evaluate structured table extraction with table-based questions. Test
  retrieval of original figures, charts and diagrams with their captions.
- Where answers require visual interpretation, evaluate lightweight
  vision-language options including SmolVLM and Qwen2.5-VL. Evaluate ColPali
  only when retrieval measurements justify a separate visual retrieval trial.
- Measure contextual chunk enrichment against unchanged source passages.
  Allow alternative valid evidence groups and distinguish complete support,
  partial answers and unsupported questions. Include paper overviews,
  methodology, findings and questions requiring visual or tabular evidence.

### Phases 5–6 — Integrate retrieval and persistent research

- Integrate the selected retrieval components into the existing seven-stage
  LangGraph workflow. Preserve Conversation API compatibility and SSE streaming.
  Persist original questions and effective retrieval queries separately.
- Use bounded, relevant history including assistant references. Resolve
  follow-ups such as “explain the second point”. Treat history as context
  and independently retrieve source evidence for each factual claim.
- Produce structured answers and preserve the non-blocking evidence checkpoint.
  Keep conversations, research runs and recovery persistent across restarts.
- Retain visual provenance with paper ID and version, page, region coordinates
  where available, figure and table identifiers, captions and source references.

### Phase 7 — Chat-first persistent research workspace

- Present structured Markdown, equations and tables. Embed original figures
  and charts where available. Make evidence expandable and agent progress
  collapsible. Link each citation to the correct PDF page and highlight only
  verified source passages.
- Support History, rename, refresh and continuation of the same conversation.

### Phases 8–9 — Evaluation, monitoring and deployment

- Break down evaluation by evidence type. Monitor model latency, cost and
  resource consumption. Assess deployment feasibility and verify fallback
  behavior when models are unavailable or resource limits are reached.
- Enforce and test user authorization for original PDFs, page images, extracted
  figures, tables, visual evidence and all associated asset endpoints.

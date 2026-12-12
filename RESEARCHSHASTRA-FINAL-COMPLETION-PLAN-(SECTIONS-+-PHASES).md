RESEARCHSHASTRA: FINAL COMPLETION PLAN (SECTIONS + PHASES)
Full-Stack Multi-Agent RAG Platform for Explainable, Traceable and Verifiable Academic Research

PRIMARY OBJECTIVE
- Complete the existing ResearchShastra codebase end to end while learning the technologies actually used.
- This is not a basic chat-with-PDF app. Users upload papers, ask research questions, get answers supported by evidence, inspect citations and understand how the system reached its answer.
- Build on existing work. Do not restart or replace the architecture. V2 is the baseline. There is no V1 vs V2 comparison anywhere.
- Working principle: learn the concept, inspect the existing implementation, build or improve, test, explain, document, commit.
- Execution is milestone-based. No fixed dates. A phase is complete when its acceptance criteria are demonstrated.

CORE WORKFLOW
- Question, Evidence, Answer, Citation, Validation, Proof.
- Every answer is grounded in retrieved material and traceable to its source paper, page and passage.

ARCHITECTURE RULE
- PostgreSQL stores relational application and workflow records. ChromaDB stores vectors and retrieval metadata. Do not replace one with the other.
- Confirm the current database and checkpointer configuration before changing anything.
- Design user_id ownership into the data model when persistence is built (Phase 6). Do not build global or shared history now and retrofit user isolation later.

SCOPE
- In scope: API and backend, authentication and ownership, PostgreSQL, ingestion, BGE embeddings, dense + BM25 + hybrid + reranking, seven-stage LangGraph, grounded generation, citation validation, abstention, persistence, user-specific conversation history, all nine sections, evaluation, observability, production, documentation.
- Deferred to a future project (keep existing code, mark as deferred, exclude from acceptance): toxicity eval, leakage eval, scope-drift eval, advanced guardrail layers, safety filters around agent/tool actions, safety dashboards. Never claim comprehensive safety hardening.
- Deferring does not reduce core platform value or block deployment. Auth, access control, input validation, rate limits and reliability are still required.
- Quality gates in scope:
  - Evidence relevance
  - Evidence sufficiency
  - Groundedness
  - Citation correctness
  - Claim support
  - Abstention accuracy
  - State and output validation
  - Persistence and recovery


RESEARCH CHAT AND HISTORY REQUIREMENT
ResearchShastra must support isolated, user-specific, persistent research conversations. Each user can create multiple conversations, with automatically generated descriptive titles. A conversation preserves its messages, selected paper context, research runs, answers, evidence, citations and associated traces. Users can revisit conversations through History and continue from where they left off. Conversations may involve a single paper, multiple selected papers or the user's broader library. All records must maintain user ownership and must never be exposed across accounts.

This is a Research Chat and History requirement, not a new phase. It is implemented inside the existing phases below.

1. Each user gets their own research workspace
- Every user has a unique user_id.
- All conversations, messages, uploaded papers, research runs, evidence, citations, traces and notes are associated with that user.
- Histories are isolated. One user must never see another user's conversations or research records.

2. History contains conversations, not disconnected questions
- A history entry is a conversation, shown with its title, paper count, message count and last-updated time (for example "Understanding Hybrid RAG Architectures, 3 papers, 8 messages, updated today").
- Clicking a history entry reopens that exact conversation with its previous messages, answers, citations, paper context and associated research runs.
- It must not start a new chat or lose the previous context. The user can continue from where they left off.

3. A conversation can involve one paper, multiple papers, or the library
- Single-paper research: questions about one uploaded paper.
- Multi-paper research: comparing or connecting several selected papers.
- Library-wide research: questions across the user's available paper collection.
- Store both concepts separately: the papers selected for the conversation, and the papers actually retrieved and used for each answer. They are not necessarily identical.
- Preserve the actual evidence and citations used for each answer.

4. Automatic conversation titles
- Each conversation gets a meaningful generated title, like ChatGPT and other assistants.
- Example: first message "Explain how RRF works in hybrid retrieval." gives the title "Understanding Reciprocal Rank Fusion".
- The title is generated from the first question or exchange by a lightweight title-generation step.
- Users can rename conversations later.
- This is a proposed UX detail added to the requirements. The original plan did not specify automatic title generation.

5. Data model and identity rules
- Conceptual relationship:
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
- A LangGraph thread_id, a conversation_id and a research run_id are not interchangeable.
- A conversation contains many messages. Each research request creates its own run and trace.

6. Where it is implemented
- Phase 1: add user ownership and conversation structure to the audit checklist.
- Phase 5: LangGraph workflow gets proper thread and run identity and state handling.
- Phase 6: store conversations, messages, user ownership, runs, evidence, citations and traces in PostgreSQL. History is recoverable after restart.
- Phase 7: build the History interface and integrate it with Research Chat. Reopen and continue previous conversations.
- Phase 9: verify authentication, ownership, access isolation and production security end to end.


PART A: THE NINE PLATFORM SECTIONS

1. Dashboard
- Overview of papers, research activity, recent runs and system usage.
- UI in Phase 7, usage figures from Phase 8.

2. Library
- Upload, manage, search and organize papers.
- Ingestion backend verified in Phase 2, UI in Phase 7.

3. Research Chat (primary interface)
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

4. Evidence Review
- Inspect retrieved and selected evidence behind an answer.
- Evidence selection built in Phases 3 and 5, UI in Phase 7.

5. Agent Trace
- Stage-by-stage execution, decisions, timings and outputs. All detailed internal info lives here, not in the chat.
- Traces stored in Phase 6, UI in Phase 7.

6. Paper Viewer
- Open a cited PDF at the exact page and passage.
- Built in Phase 7.

7. History
- User-specific, session-based research history. Each user sees only their own conversations.
- Lists conversations with title, paper count, message count and last-updated time.
- Clicking an entry reopens the exact conversation with its messages, answers, citations, paper context and research runs, and the user can continue it.
- Conversation titles are auto-generated and can be renamed.
- Storage with user ownership in Phase 6, UI in Phase 7, access isolation verified in Phase 9.

8. Notes
- Save findings with their source references.
- Notes belong to the user who created them.
- Built in Phase 7.

9. Evaluation
- Retrieval quality, answer quality, citation correctness, latency, tokens, cost, failure rate. Real runs labelled separately from test runs.
- Metrics produced in Phase 4, section built in Phase 8.


SEVEN-STAGE AGENT WORKFLOW (LangGraph orchestrates; it is not an extra agent)
1. Planner: understand the question, identify its type, create a research plan when needed. LLM-assisted.
2. Retriever: retrieve candidate passages. Retrieval services.
3. Evidence Gatherer: rank, assess and select the strongest evidence. Mostly code and ranking models.
4. Human Checkpoint: backend evidence-review logic for weak evidence. Backend workflow logic. Never waits for the user.
5. Reasoner: generate an answer grounded in selected evidence. LLM.
6. Citation Agent: map claims to supporting evidence and source locations. LLM-assisted structured mapping.
7. Validator: check evidence references, citation mapping, structure and answerability. Deterministic Python.

Checkpoint rules
- Remove Continue/Flag from the normal chat flow.
- Keep backend evidence-review logic.
- For weak evidence: continue with appropriately qualified evidence where justified, or abstain.
- Post-answer "Flag this answer" feedback is separate from the checkpoint.
- Preserve execution traces.
- A LangGraph interrupt that waits for the user is not part of the normal chat journey.


PART B: THE 11 BUILD PHASES

Phase 1: Repository and architecture audit
- Sections: none (audit).
- Verify branch, commit, working tree, frontend, backend, database, Chroma, migrations, retrieval services and the LangGraph implementation.
- Current state to preserve: on the main branch, synchronized with origin/main, working tree not clean (requirements.txt modified, ARCHITECTURE_AUDIT.md untracked). Keep both, do not discard or overwrite them.
- Identify actual implementations and any broken or duplicated components.
- Check whether the data model already has user_id ownership and a conversation, message and run structure.
- Report the actual existing flow end to end, from API and auth to testing, marking each part working, partial or missing.
- Do not change anything yet.
- Exit: verified implementation matrix and dependency map.

Phase 2: Existing RAG and backend baseline
- Sections: Library (backend).
- Reproduce the existing PDF upload-to-retrieval-to-answer path.
- Verify extraction, chunking, embeddings, Chroma indexing, citations and abstention.
- Start the basic evaluation harness here.
- Record latency and failures.
- Exit: working, reproducible baseline.

Phase 3: Hybrid retrieval and reranking
- Sections: Evidence Review (backend).
- Add or complete BM25, dense retrieval, fusion (RRF or normalized scores), cross-encoder reranking (top 20 to top 5) and optional MMR, only where justified.
- Measure retrieval quality and latency. Choose the configuration by measured results, not assumption.
- Exit: retrieval configuration chosen on measured metrics.

Phase 4: Evaluation and benchmarking
- Sections: Evaluation (data).
- Build the gold dataset: 5-10 papers, 10-15 annotated answerable and unanswerable questions.
- Retrieval: Recall@1/3/5/10, MRR, Precision@K, NDCG@K.
- Evidence: Evidence Precision/Recall/F1.
- Generation: faithfulness/groundedness, answer relevance, citation correctness, unsupported-claim rate, abstention accuracy.
- Oracle evidence tests to separate retrieval failures from generation failures.
- Operational: mean/P50/P95 latency, per-stage timing, tokens, LLM calls, estimated cost, throughput, failure rate.
- Save raw results with dataset, config, model and revision.
- Safety evals (toxicity, leakage, scope drift) are deferred.
- Exit: reproducible metrics with raw results stored.

Phase 5: Seven-stage LangGraph workflow
- Sections: Research Chat (backend), Evidence Review, Agent Trace (data).
- Verify and optimize Planner, Retriever, Evidence Gatherer, backend checkpoint, Reasoner, Citation Agent and Validator.
- Enforce state contracts. Remove unnecessary LLM calls.
- Give the workflow proper thread_id and run_id identity and state handling. Keep thread_id, conversation_id and run_id distinct.
- Check the actual output at every stage.
- Exit: reliable, justified agent workflow.

Phase 6: Citation validation, persistence and reliability
- Sections: Research Chat (backend), Agent Trace (storage), History (storage).
- Complete citation validation (claim-to-evidence mapping) and abstention.
- Implement the non-blocking backend checkpoint and optional post-answer feedback.
- PostgreSQL-backed persistence, run lifecycle states, trace storage.
- Store users' conversations, messages, run records, evidence, citations and traces with user_id ownership built into the data model.
- Store the conversation's selected papers separately from the papers retrieved for each answer.
- Store conversation titles (auto-generated, renamable) and metadata.
- History is recoverable after restart.
- Duplicate-request handling, failure recovery, restart tests.
- Exit: restart-safe research execution with user-owned, persistent conversation history.

Phase 7: Full-stack application and Research Chat
- Sections: all nine, with Research Chat as the primary interface.
- Integrate Dashboard, Library, Research Chat, Evidence Review, Agent Trace, Paper Viewer, History, Notes and Evaluation.
- Implement the chat behaviour listed under Section 3: SSE progress, collapsed summary, inline citations, PDF passage navigation, evidence/source panels, feedback, loading/error/empty/abstention states.
- Build the History interface: list the user's conversations with title, paper count, message count and last-updated time. Reopen a conversation with its full context and continue it. Rename conversations. Single-paper, multi-paper and library-wide paper selection in the chat.
- Verify full browser journeys.
- Exit: fully functional application.

Phase 8: Evaluation dashboard and observability
- Sections: Evaluation, Dashboard (usage).
- Store benchmark results. Show retrieval, answer, citation, latency, token, cost and failure metrics in the Evaluation and dashboard views.
- Per-run performance tracking tied to real application runs. Real usage labelled separately from test runs.
- Exit: measurable application performance shown in the platform.

Phase 9: Production testing and deployment
- Docker and environment configuration, production PostgreSQL.
- Authentication and ownership, CORS, upload validation (type, size), rate limits.
- Verify access isolation end to end: one user can never see another user's conversations, papers, runs, citations, traces or notes.
- Health and readiness checks, deployment, smoke tests, production recovery tests, rollback.
- Advanced safety guardrails are explicitly deferred.
- Exit: publicly accessible, smoke-tested application.

Phase 10: Documentation and demonstration
- Architecture, API and setup documentation.
- Evaluation report with real metrics only.
- Screenshots and demo recording.
- Evidence-backed project results.
- Exit: professional project presentation.

Phase 11: Technical interview preparation
- Explain the full system: RAG, retrieval, LangGraph, database, frontend/backend, evaluation, deployment, debugging, trade-offs.
- Project-focused mock interview with a gap report.
- Exit: independent technical explanation of the whole system.


MILESTONES
1. Understand and verify the existing system: Phase 1.
2. Complete the RAG engine: Phases 2-4.
3. Complete the AI workflow and backend reliability: Phases 5-6.
4. Build the complete application experience: Phase 7.
5. Make the platform measurable: Phase 8.
6. Production completion: Phase 9.
7. Present and defend the project: Phases 10-11.


DEPENDENCY RULES
- The eval harness starts in Phase 2, grows in Phase 3 and is formalized in Phase 4. Never optimize retrieval without measuring it.
- Backend acceptance in Phase 6 comes before full frontend integration in Phase 7.
- User ownership (user_id) is designed into the Phase 6 data model. Authentication is completed and hardened in Phase 9, but the data model supports it from the start.
- Do not rebuild ingestion, BGE or Chroma if they already work. Verify and improve only what evidence requires.
- Phase status labels: specified, implemented, tested, accepted, optimized, production-ready. They are not interchangeable.
- No metric may be reported unless it came from a real run of the eval suite. Do not invent numbers.


FINAL ACCEPTANCE
- Repository: correct branch, clean reviewed changes, reproducible setup.
- Ingestion, retrieval, reranking and evaluation verified with reproducible results.
- All seven stages run with valid state and expected outputs.
- Backend checkpoint works without blocking normal chat.
- Citations map to valid paper, page and passage. Insufficient-evidence questions are handled correctly.
- Runs, messages, traces and citations survive restart and can be recovered.
- Each user has their own isolated, persistent conversation history. Reopening a conversation restores its messages, answers, citations, paper context and runs, and the user can continue it. Conversations have generated, renamable titles.
- No user can access another user's conversations or records.
- All nine sections work and share consistent data. Research Chat streaming, progress, answers, citations, panels and feedback work.
- Backend, frontend, integration and browser tests pass. Application is deployed and smoke-tested.
- Documentation, demo and notes are complete.

Final test journey
- Register/login, upload a paper, wait for ingestion, open Research Chat, ask a question, watch agent progress, get a grounded answer, click a citation, open the correct PDF passage, revisit the answer from History (reopening the same conversation), inspect its Agent Trace.
- Also verify the backend records, database persistence and recovery behind that journey.

COMPLETION PRINCIPLE
- Do not stop at a partial feature, a green build or a demo-only path.
- If a real external blocker prevents deployment or an acceptance test, record it explicitly instead of claiming completion.
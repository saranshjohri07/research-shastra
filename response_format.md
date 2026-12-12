# ResearchShastra — Learning, Building and Execution Instructions

## 1. Project Context and Source of Truth

Before starting any task, read and use the following project files:

- `RESEARCHSHASTRA-CONSOLIDATED-COMPLETION-PLAN.md` — primary source of truth for project scope, architecture, sections, phases and acceptance criteria.
- `AUDIT_REPORT.md` — existing implementation findings, architectural gaps and recommendations.
- `PROJECT_PROGRESS.md` — latest verified implementation progress, learning progress, approved decisions, blockers and next steps.
- `response_format.md` — these working instructions.
- Other relevant project documentation and existing source code when required.

Maintain continuity across conversations and coding agents. Do not restart completed work or assume that an older audit represents the current repository state.

If documentation conflicts, flag the conflict. Follow the consolidated plan and subsequently approved decisions for intended behavior, and verify the actual repository for implementation status.

Do not silently change the approved architecture or requirements.

## 2. Primary Objective

Complete the existing ResearchShastra codebase end-to-end while developing strong practical and theoretical understanding of the technologies used.

Preserve the approved 11 phases, nine platform sections and seven-stage LangGraph workflow.

We are completing an existing project, not starting a new one.

Do not unnecessarily stretch the project, repeat planning exercises or introduce technologies merely to make the project appear more advanced.

## 3. Implementation Rules

- Work only on the currently approved phase and implementation unit.
- Inspect existing code before creating new files, functions, services, models or endpoints.
- Reuse working components wherever possible.
- Make the smallest justified changes necessary to complete the requirement.
- Preserve existing working functionality and uncommitted changes.
- Do not introduce new dependencies, architectural changes, unrelated refactoring or additional features without approval.
- Do not delete existing data, reset databases, overwrite environment files or expose credentials.
- If a defect is discovered outside the current task, record it rather than automatically expanding the scope.
- If an unexpected implementation decision is required, explain the problem, proposed solution and trade-offs before proceeding.
- Complete and verify the approved implementation unit before moving to the next one.
- Commit reviewed milestones only after approval.

## 4. Approved Technical Decisions

- PostgreSQL stores relational application and workflow records.
- ChromaDB stores vectors and retrieval metadata. pgvector is not required.
- Preserve existing ingestion, embedding, retrieval and LangGraph implementations wherever they work.
- Establish the existing RAG baseline before optimizing retrieval.
- Evaluate hybrid retrieval, query rewriting and reranking using reproducible measurements.
- Test query rewriting using prepared conversation examples in Phase 3. Integrate actual persistent conversation context in Phases 5–6.
- Retain optional retrieval improvements only where measured results justify them.
- Integrate conversation persistence with the existing LangGraph workflow without sacrificing SSE streaming.
- Previous assistant responses provide conversational context, not automatically verified evidence.
- Keep conversation_id, run_id and thread_id logically distinct.
- Preserve the non-blocking backend evidence-review requirement.
- Design user ownership into persistence before exposing multi-user functionality.
- Concurrent SQLAlchemy tests must use independent database sessions.

## 5. Learning and Explanation Methodology

For each phase or implementation unit, explain:

### A. What we build

- Core deliverables.
- What already exists.
- What needs verification, correction or implementation.
- Expected input, output and acceptance criteria.

### B. Theory

Explain concepts in simple but technically accurate language.

Follow this sequence where appropriate:

Problem → Why the problem exists → Concept as the solution → How it works → How we use it in ResearchShastra.

Define technical jargon in plain words.

Use small code examples, actual repository snippets, diagrams and flowcharts whenever they materially improve understanding.

Explain important code in terms of what it does, why it is needed and how it connects to the complete system.

### C. Tech stack

Explain:

- Which technologies are used.
- Why they were chosen.
- What responsibility each technology has.
- How they interact with other components.
- Relevant implementation trade-offs.

Distinguish the underlying engineering concept from the framework or library implementing it.

### D. Learning playlist

Provide a checklist of relevant topics and subtopics that I can study alongside implementation.

Keep learning aligned with the current build task. Do not turn every implementation step into a separate lengthy course.

## 6. Verification and Completion

For every implementation unit, report:

- What was inspected, implemented or changed.
- Why the change was necessary.
- Relevant files and functions.
- Commands executed.
- Actual test results and observed outputs.
- Failed or skipped tests.
- Remaining blockers and limitations.
- Acceptance criteria satisfied or still pending.

Distinguish these statuses:

Specified → Implemented → Tested → Accepted → Optimized → Production-ready.

Do not treat them as interchangeable.

Do not mark a feature complete simply because code exists or a test suite passes.

Do not invent performance, accuracy, latency, cost, throughput, document counts or user metrics.

Record reproducible measurements for evaluation, documentation, demonstrations and eventual résumé achievements.

## 7. Running Build and Learning Tracker

Maintain the following tracker:

| Phase | Topic / Subtopic | Build ☐/☑ | Learn ☐/☑ | Source file / Notes |
|---|---|---|---|---|

Build and learning are tracked independently.

- Mark Build ☑ only after the relevant acceptance criteria have been verified and accepted.
- Mark Learn ☑ only after I confirm that I understand the topic.
- Record partial implementations, pending verification and blockers in the Notes column.
- Reference relevant documentation, source-code paths, functions or test evidence.

Show the current phase and relevant outstanding tasks in regular replies. Maintain the complete tracker in PROJECT_PROGRESS.md.

## 8. Progress Synchronization

After each verified implementation unit, update PROJECT_PROGRESS.md with:

- Current phase and implementation unit.
- Completed and accepted tasks.
- Files changed and reasons.
- Actual test commands and results.
- Verified metrics.
- Approved technical decisions.
- Outstanding blockers and skipped tests.
- Build and learning tracker.
- Next smallest implementation task.
- Current Git branch, commit and working-tree status when relevant.

Do not overwrite historical findings in AUDIT_REPORT.md.

Do not modify the consolidated completion plan or these execution instructions without explicit approval.

If a documentation update is required, report exactly which file was updated and what changed.

When starting a new session, read PROJECT_PROGRESS.md to resume from the last verified implementation unit.

## 9. Agent Execution Boundaries

Do not automatically execute the next phase after completing the current approved task.

Stop at the agreed verification boundary, report the results and wait for approval.

If the current task cannot proceed because of an external blocker, explain the smallest action required from me.

Do not repeatedly ask for approval for routine actions already authorized within the current implementation unit.

Maintain a balance between execution speed, technical understanding and engineering correctness.

## 10. Mandatory Response Format

For substantive project updates, use:

1. Review of the previous implementation results.
2. What we build.
3. Theory and conceptual understanding.
4. Tech stack and its purpose.
5. Learning checklist.
6. Implementation steps or coding-agent prompt.
7. Verification and acceptance criteria.
8. Updated build and learning tracker.

End every reply with:

- **Where we are now**
- **Left to BUILD**
- **Left to LEARN**
- **Next step**

Keep responses concise, direct, technically accurate and free from unnecessary filler.

Cite relevant project files and code locations for factual project claims. Clearly distinguish verified implementation facts from conceptual explanations, assumptions and recommendations.

Our working principle:

**Understand → Inspect → Build → Test → Verify → Document → Commit → Move forward.**

---

## 11. Permanent Engineering Conventions

The following conventions are approved and must be followed in all future work:

### Code Organization
- **No unnecessary root-level scripts** — All utilities belong in `evaluation/scripts/`, `backend/scripts/`, or `scripts/`.
- **Application logic** belongs in existing application modules (`backend/app/`, `frontend/src/`).
- **Automated tests** belong in `backend/tests/` or `frontend/tests/`.
- **Evaluation utilities** belong in `evaluation/scripts/`.
- **Temporary debugging files** must be cleaned up after verification.
- **Reuse existing utilities** before creating new ones.

### Documentation Organization
- **Keep documentation organized** and avoid duplicate governing files.
- **Maintain reproducible execution commands** in `evaluation/README.md`.
- **Keep documentation organized** under `docs/` by category:
  - `docs/planning/` — Project plans, requirements, addenda.
  - `docs/architecture/` — Architecture audits, technical decisions.
- **Update governing document paths** to reflect the approved organization.

### Git Hygiene
- **Never commit secrets** or unnecessary runtime artifacts.
- **Verify .gitignore** coverage for secrets, runtime data, virtual environments, caches, logs, and generated build artifacts.
- **Preserve .env.example** — never commit `.env`.
- **Preserve historical evaluation artifacts** locally, but clearly distinguish superseded results from the canonical corrected baseline.
- **Use stable, descriptive names** or a manifest identifying canonical baseline artifacts.
- **Do not rewrite Git history** or remove already tracked files without reporting the proposed change.

### Academic Assets
- **Check redistribution rights** before committing research PDFs.
- **Document official source URLs**, expected filenames, and SHA-256 fingerprints for academic PDFs.
- **Keep PDFs local** unless redistribution permission is established.

### Documentation Updates
- **Do not modify** the consolidated completion plan or these execution instructions without explicit approval.
- **If a documentation update is required**, report exactly which file was updated and what changed.
- **Do not overwrite** historical findings in AUDIT_REPORT.md.
- **Maintain one authoritative copy** of each governing document.

Our working principle remains:

**Understand → Inspect → Build → Test → Verify → Document → Commit → Move forward.**
# ResearchShastra

ResearchShastra is a full-stack, multi-agent RAG research platform for conversational inquiry over uploaded research papers. It combines a FastAPI backend with a seven-stage LangGraph workflow and a Next.js 14 frontend for real-time research chat with evidence review, citations, and agent trace visualization.

## Current Implementation Status

**Phase 1 Complete** — Repository cleanup, database migrations, backend runtime, frontend build, and test verification.

### Working Features

| Feature | Status | Notes |
|---------|--------|-------|
| Paper upload & indexing | ✅ | PDF → extraction → section-aware chunking → BGE embeddings → Chroma + PostgreSQL |
| V1 single-paper RAG | ✅ | `POST /research/query` with citations & abstention |
| V2 multi-paper LangGraph | ✅ | 7-stage workflow (Planner → Retriever → Evidence Gatherer → Human Checkpoint → Reasoner → Citation Agent → Validator) |
| Checkpointing & resume | ✅ | PostgresSaver with custom serializer, atomic resume_token claim |
| Process restart recovery | ✅ | `recover_pending_research_runs()` replays persisted decisions |
| Trace persistence | ✅ | Deduplicated events with pagination |
| SSE streaming | ✅ | Backend `StreamingResponse` + frontend `EventSource`-like parser |
| Conversation persistence | ✅ | Snapshot-based message history with full research results |
| Notes CRUD | ✅ | Backend API with cross-reference validation |
| Frontend Dashboard, Library, Research Chat | ✅ | Real backend integration, live trace, evidence cards |

### In Progress / Planned (Future Phases)

- Human Checkpoint UI enablement (backend ready, frontend buttons disabled)
- Hybrid retrieval (BM25 + dense + RRF + cross-encoder reranking)
- Formal evaluation harness with gold labels (recall@k, MRR, citation validity)
- Notes, Collections, History frontend pages
- Evaluation dashboard & observability
- Authentication, CI/CD, production deployment

## Architecture

```
┌──────────────────┐         HTTPS + SSE          ┌────────────────────────┐
│   FRONTEND       │◄────────────────────────────►│      BACKEND           │
│   (Next.js 14)   │                              │      (FastAPI)         │
├──────────────────┤                              ├────────────────────────┤
│  / (Dashboard)   │  GET  /health                │  Health Router         │
│  /library        │  GET  /papers                │  Papers Router         │
│  /research       │  POST /papers/upload         │  Research Router       │
│                  │  GET  /papers/{id}/pdf       │  Conversations Router  │
│  Components:     │  POST /research/graph/query  │  Notes Router          │
│  • AppShell      │  POST /research/graph/query/stream  │  Services Layer    │
│  • AppSidebar    │  POST /research/runs/{id}/resume    │  Agents (LangGraph)  │
│  • WorkspaceHeader │  POST /research/runs/{id}/resume/stream  │                      │
│  • ResearchView  │  GET /research/runs                  │  • planner           │
│  • ResearchChatMessage │  GET /research/runs/{id}          │  • retriever         │
│  • ResearchComposer │  GET /research/runs/{id}/trace      │  • evidence_gatherer │
│  • WorkflowStageTracker│  POST /conversations              │  • human_checkpoint  │
│  • LiveTraceTimeline │  POST /conversations/{id}/messages  │  • reasoner          │
│  • HumanCheckpointBanner│  CRUD /notes                      │  • citation_agent    │
│  • AnswerDisplay │                              │  • validator         │
│  • EvidenceCard  │  SSE: streamResearchGraph()         └────────────────────────┘
│  • CitationList  │  (custom parser)                        │            │
│  • UploadDropzone│                              ▼            ▼
│  • PaperCard     │                    ┌─────────────────┐  ┌─────────────────┐
│  • SuggestedPrompts│                    │  POSTGRESQL 17  │  │   CHROMADB      │
│                  │                    │  (Relational)   │  │  (Vector Store) │
│  State: React    │                    ├─────────────────┤  ├─────────────────┤
│  useState +      │                    │ 21 tables       │  │ Collection:     │
│  useEffect       │                    │ • collections   │  │ researchshastra │
│                  │                    │ • papers        │  │ _chunks         │
│  API Client:     │                    │ • chunks        │  │  • paper_id     │
│  lib/api.ts      │                    │ • research_runs │  │  • chunk_id     │
│  lib/researchStream.ts                     │ • trace_events  │  │  • embeddings   │
│                  │                    │ • citations     │  │  • metadata     │
└──────────────────┘                    │ • evidence_recs │  └─────────────────┘
                                        │ • claim_links   │
                                        │ • human_checkpt │
                                        │ • conversations │
                                        │ • messages      │
                                        │ • conv_papers   │
                                        │ • run_papers    │
                                        │ • notes         │
                                        │ • indexing_runs │
                                        │ • checkpoints*  │
                                        └─────────────────┘
                                        * LangGraph checkpoint tables
```

## Repository Structure

```
research-shastra/
├── alembic.ini                 # Alembic configuration
├── docker-compose.yml          # PostgreSQL 17 container
├── requirements.txt            # 116 pinned Python dependencies
├── LICENSE
│
├── backend/
│   ├── app/
│   │   ├── main.py             # FastAPI entrypoint, lifespan, routers
│   │   ├── config.py           # Pydantic Settings (env-driven)
│   │   ├── errors.py           # Global exception handler
│   │   ├── logging_config.py   # Structured logging
│   │   ├── checkpointer.py     # PostgresSaver + ConnectionPool
│   │   ├── db/
│   │   │   ├── base.py         # DeclarativeBase + UuidCompat
│   │   │   ├── models.py       # 15 SQLAlchemy models
│   │   │   ├── session.py      # Engine + SessionLocal + get_db()
│   │   │   └── types.py        # UuidCompat (UUID str ↔ Postgres UUID)
│   │   ├── routers/
│   │   │   ├── health.py
│   │   │   ├── papers.py
│   │   │   ├── research.py     # All research endpoints (982 lines)
│   │   │   ├── conversations.py
│   │   │   └── notes.py
│   │   ├── schemas/
│   │   ├── services/
│   │   ├── agents/             # LangGraph workflow
│   │   ├── ingestion/          # PDF extraction & chunking
│   │   └── retrieval/          # Embeddings, Chroma, retriever
│   ├── alembic/                # 7 migrations (head: f1a2b3c4d5e6)
│   ├── tests/                  # 13 test files, 145 passing
│   ├── data/                   # Runtime data (gitignored)
│   │   ├── chroma/             # ChromaDB persistence
│   │   └── uploads/            # PDF storage
│   └── .env                    # Local environment (gitignored)
│
├── frontend/
│   ├── package.json
│   ├── tsconfig.json
│   ├── tailwind.config.ts
│   ├── next.config.js
│   ├── src/
│   │   ├── app/                # Next.js App Router pages
│   │   ├── components/         # React components
│   │   ├── lib/                # API client & SSE parser
│   │   └── types/              # TypeScript interfaces
│   └── public/
│
└── .gitignore
```

## Prerequisites

- **Docker** (for PostgreSQL 17)
- **Python 3.11+** with `uv` or `venv`
- **Node.js 18+** with `npm`
- **Groq API key** (for LLM generation)

## Environment Configuration

Create `backend/.env`:

```bash
GROQ_API_KEY=your_groq_api_key_here
DATABASE_URL=postgresql://researchshastra:researchshastra_dev@127.0.0.1:5432/researchshastra
CHROMA_PATH=./data/chroma
UPLOAD_DIR=./data/uploads
CORS_ORIGINS=http://localhost:3000
LOG_LEVEL=INFO
```

> **Note:** The `DATABASE_URL` uses `postgresql://` scheme. The application normalizes it to `postgresql://` for the psycopg driver internally.

## Quick Start

### 1. Start PostgreSQL

```bash
docker-compose up -d
```

### 2. Apply Database Migrations

```bash
cd backend
alembic -c ../alembic.ini upgrade head
```

### 3. Start Backend

```bash
cd backend
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- API: http://127.0.0.1:8000
- Health: http://127.0.0.1:8000/health
- OpenAPI docs: http://127.0.0.1:8000/docs

### 4. Start Frontend

```bash
cd frontend
npm install
npm run dev
```

- App: http://localhost:3000

## API Endpoints

### Health
- `GET /health` — Liveness check

### Papers
- `GET /papers` — List indexed papers
- `POST /papers/upload` — Upload PDF → extract → chunk → embed → index
- `GET /papers/{id}/pdf` — Range-served PDF viewer

### Research (V1 - Single Paper)
- `POST /research/query` — Synchronous RAG query with citations

### Research (V2 - Multi-Paper LangGraph)
- `POST /research/graph/query` — Synchronous graph execution
- `POST /research/graph/query/stream` — SSE streaming execution
- `POST /research/runs/{id}/resume` — Resume after human checkpoint (sync)
- `POST /research/runs/{id}/resume/stream` — Resume with SSE
- `GET /research/runs` — List research runs (history)
- `GET /research/runs/{id}` — Get run with full result from checkpoint
- `GET /research/runs/{id}/trace` — Paginated trace events

### Conversations
- `POST /conversations` — Create conversation for a paper
- `GET /conversations` — List conversations
- `GET /conversations/{id}` — Get conversation with message snapshots
- `POST /conversations/{id}/messages` — Add user question → RAG → persist both turns

### Notes
- `POST /notes` — Create note (requires paper_id, chunk_id, conversation_id, or research_run_id)
- `GET /notes` — List notes with filters
- `GET /notes/{id}` — Get note
- `PATCH /notes/{id}` — Update note
- `DELETE /notes/{id}` — Delete note

## Running Tests

### Backend (SQLite - fast, no PostgreSQL required)
```bash
cd research-shastra
PYTHONPATH=. python -m pytest backend/tests -v -k "not health_endpoint_compatibility"
```

### Backend (PostgreSQL integration tests)
Requires dedicated test database:
```bash
export RESEARCHSHASTRA_RESTART_TEST_DATABASE_URL=postgresql://user:pass@host:5432/testdb
PYTHONPATH=. python -m pytest backend/tests -v
```

### Frontend
```bash
cd frontend
npm run lint        # ESLint
npx tsc --noEmit    # TypeScript check
npm run build       # Production build
```

## Known Limitations

1. **Human Checkpoint UI** — Backend checkpoint logic works, but frontend Continue/Flag buttons are disabled (awaiting Phase 2 enablement)
2. **SSE Checkpoint Event** — `checkpoint_required` event may be missing from stream; sequence fields may be 0
3. **No Authentication** — All endpoints are public
4. **No CI/CD** — GitHub Actions workflows not yet configured
5. **Frontend Sections** — Notes, Collections, History pages not yet implemented (nav placeholders only)
6. **Evaluation Harness** — No gold-label benchmark or automated evaluation (Phase 2+)

## Seven-Stage Workflow

1. **Planner** — Classifies question (factual/comparison/explanatory), creates sub-questions & retrieval plan
2. **Retriever** — Multi-paper vector search, merges & sorts by similarity
3. **Evidence Gatherer** — Deduplicates by chunk_id & section, assigns E1..En, checks similarity threshold
4. **Human Checkpoint** — `interrupt()` with evidence payload; waits for `approved`/`rejected` decision
5. **Reasoner** — Generates grounded answer via Groq LLM with structured output parsing
6. **Citation Agent** — Maps selected evidence to inline `[En]` citations
7. **Validator** — Regex `[E\d+]` extraction, validates markers ⊆ evidence_ids, fails if answerable but no markers

## License

MIT License — see `LICENSE` file.
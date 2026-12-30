# ResearchShastra — Project Progress Record

**Last Updated** 2026-12-30

**Phase 3 retrieval engineering is complete.** Phases 3.1–3.5 are accepted for development. Phase 4 is next and has not started. Earlier next-step notes are historical.

**Repository** Phase 3 closes on local `main` from Phase 2 parent `7b2664a`. The local corpus and two excluded diagnostic results remain outside the commit.

| Phase | Topic | Build | Learn | Notes |
|---|---|---|---|---|
| 3.1 | BM25 | ☑ | ☐ | Accepted for development |
| 3.2 | Hybrid Retrieval and RRF | ☑ | ☐ | Accepted for development |
| 3.3 | Cross-Encoder Reranking | ☑ | ☐ | Accepted for development, optional and disabled by default |
| 3.4 | Query Rewriting | ☑ | ☐ | Accepted for development on prepared conversations |
| 3.5 | Retrieval Configuration Selection | ☑ | ☐ | Accepted for development |

### Phase 3 closure

Selected for future integration in Phases 5–6

```python
RetrievalConfig(
    method="hybrid",
    rewrite=True,
    cross_encoder=False,
    candidate_depth=10,
    top_k=5,
    rrf_k=60,
)
```

The application retains its existing dense retrieval defaults. Cross-encoder
reranking remains an optional quality-focused configuration requiring broader
validation. The retrieval measurements do not establish improvements in
generation or abstention. No learning item has been confirmed for Phase 3.

**Outstanding findings**

- Q04/W02 still miss the final five. W11 shows context dilution. W13 has
  overlapping alternative evidence. Section-aware overview experiments
  helped W05/W06 but fragmented section metadata limits generalization.
- Cold-start variability, extreme latency outliers and cross-process ranking
  variation remain open. REL-001 concurrent trace duplication is unresolved.
- Assistant-only reference resolution and multi-paper retrieval coordination
  remain future integration work.
- Closure regression with `.venv/Scripts/python.exe -m pytest backend/tests -q -rs --tb=short`
  passed 240 with zero failures. Four disposable PostgreSQL tests were skipped
  (one note migration and three restart tests).

**Artifact inventory** Eight primary results comprise seven JSON files and
one Markdown report. The separate frozen conversation dataset brings the
dataset-plus-results count to nine. The 29-file scope also includes five
retrieval modules, five test modules, seven utilities and three documents.
The result snapshots retain local paper and chunk IDs, model revisions,
timings and hashes for reproduction. Use the matching indexed snapshot
and preserve line endings when comparing byte-level fingerprints.

### Proposed requirements for later phases

The authorized integration addendum in docs/planning/RESEARCHSHASTRA-CONSOLIDATED-COMPLETION-PLAN.md now records these requirements and the later evaluation, monitoring and authorization work. No later-phase implementation has started.

- **Phase 4** Evaluate layout-aware PDF parsing, structured table extraction,
  figure, chart and diagram retrieval, scanned PDFs and OCR. Assess Docling,
  PyMuPDF and visual-language models. Include table and visual evidence questions
  and measure whether contextual chunk enrichment is justified.
- **Phases 5–6** Support structured research answers and evidence-grounded visual
  understanding where needed. Preserve visual provenance including paper IDs,
  pages, table and figure identifiers and coordinates where available. Retain
  non-blocking evidence checkpoints, persistent conversations and research runs.
- **Phase 7** Evaluate a chat-first interface with structured Markdown, lists,
  tables, equations, inline relevant tables, figures and charts, expandable and
  collapsible evidence and agent activity, clickable citations, exact PDF
  navigation and passage highlights. Preserve persistent chats, History,
  rename, refresh and continuation.

### Phase 3.1

`backend/app/retrieval/bm25.py` adds independent bm25_search over indexed chunks. Paper-local term counts are rebuilt each query. Raw scores are unsuitable for dense thresholds. No API, ingestion, schema, dependency or default changes.

`evaluation/scripts/compare_bm25.py` reuses Phase 2 metrics. Run `python -m evaluation.scripts.compare_bm25` in the project environment per evaluation/README.md. Saved paired rankings and hashes in `evaluation/results/pilot_v1_dense_vs_bm25.json`.

| Q01–Q06 | Recall @1/3/5/10 | Precision @1/3/5/10 | MRR | Evidence-F1 | Mean ms |
|---|---|---|---|---|---|
| Phase 2 HTTP, 1797082168 | .0833/.1667/.4167/.4167 | .1667/.1111/.1333/.0667 | .2639 | .1149 | Not comparable |
| Dense direct | .2500/.3333/.5833/.7500 | .3333/.1667/.1667/.1000 | .4514 | .1765 | 65.32 |
| BM25 direct | .2500/.4167/.5833/.7500 | .3333/.1667/.1333/.1000 | .4685 | .1765 | 12.89 |

One warm sample per question. The Phase 3.2 replay below resolves the HTTP discrepancy. Six questions cannot establish general superiority.

`python -m pytest backend/tests -q -rs --tb=short` with PostgreSQL passed 187 including seven cases in backend/tests/test_bm25.py. Four disposable database tests skipped (one migration, three restart). Restricted run stopped after connection stalls. First database-enabled run passed 186 with one concurrent trace failure (four rows vs three). Its cleanup follows the assertion so a test run may remain. Rerun passed without changes. Track separately.

### Phase 3.2

`backend/app/retrieval/hybrid.py` adds opt-in hybrid_search and fuse_rrf. Both sources return up to ten candidates independently. Fuse by chunk ID within the paper, retaining each first rank and raw score. Rank by reciprocal sum with k=60, then chunk index and ID. Candidate depth, k and final count are configurable. Dense stays the default. HybridEvidence has no cosine similarity field.

The historical HTTP fingerprint says five but evaluate_retrieval.py requested ten. Gold mappings matched exactly. Q01, Q02, Q04 and Q05 had identical ordered IDs across all ten ranks. Q03 and Q06 timed out after 30 seconds and counted as zero. Q03 recovered one of one at rank 1, adding 1/6 to macro Recall@5. Q06 recovered one of one at rank 8, affecting Recall@10. The historical HTTP total cannot identify which stage timed out.

---

### Phase 3.2 verification

`python -m evaluation.scripts.compare_rrf` saved `evaluation/results/pilot_v1_rrf.json`. Final paired fusion was replayed separately on the saved candidates using finish_report. See evaluation/README.md for reproduction.

| Q01–Q06 | Recall 1/3/5/10 | Precision 1/3/5/10 | MRR | Cold / warm P50 / P95 ms |
|---|---|---|---|---|
| Dense | .2500/.4167/.5833/.7500 | .3333/.2222/.1667/.1000 | .4544 | 16789/63.83/78.90 |
| BM25 | .2500/.4167/.5833/.7500 | .3333/.1667/.1333/.1000 | .4685 | 130/12.61/38.19 |
| Paired RRF | .2500/.6667/.6667/.7500 | .3333/.2778/.1667/.1000 | .4722 | 18929/74.45/118.00 |

All had evidence precision .1000, recall .7500 and F1 .1765. At five dense alone found Q02 and a second Q05 chunk, BM25 alone found Q06. At ten both shared all six hits. Paired RRF improved Q01 and Q06 vs dense, demoted Q02 and left Q03–Q05 unchanged. Q04 remained a miss.

Fresh dense processes varied despite stable warm rankings. Paired quality reuses identical candidates. Independent live hybrid timing includes both searches and fusion, 60 warm samples per method. Live hybrid Recall@3 was .5000 and MRR .4583. Keep dense default given the small cohort, latency cost and variation.

`python -m pytest backend/tests/test_hybrid.py backend/tests/test_bm25.py -q` passed 15. `python -m pytest backend/tests -q -rs --tb=short` passed 195 with four disposable database skips (migration and restart). REL-001 remains open.

### Phase 3.3 verification

`backend/app/retrieval/reranker.py` provides rerank and opt-in reranked_search.
Local cross-encoder/ms-marco-MiniLM-L-6-v2 revision
`233902d25c440f23af6f7d6e94d2946bac0bee0a` runs on Ryzen 5 5600H CPU
with Sentence Transformers 6.1.0 and PyTorch 2.14.1+cpu, batch 8, 512 tokens,
six benchmark threads. Source evidence stays attached with its scores and
provenance. Reranker logits have no cosine gate. Dense remains the default.

Run `python -m evaluation.scripts.benchmark_reranking`, then
`python -m evaluation.scripts.analyze_reranking` and
`python -m evaluation.scripts.repeat_dense_timing` as documented in
evaluation/README.md. See evaluation/results/pilot_v1_reranking*.json.
Paired and live rankings matched for Q01–Q06. The six depth-20 unions
contained 26, 27, 25, 27, 27 and 28 distinct chunks before taking 20.

| Configuration | Depth | Candidate recall | R@3 | R@5 | R@10 | MRR@10 | NDCG@5 | NDCG@10 | F1@5 | F1@10 |
|---|---|---|---|---|---|---|---|---|---|---|
| Dense | 10/20 | .750/.833 | .333 | .583 | .750 | .451 | .436 | .488 | .259 | .176 |
| BM25 | 10/20 | .750 | .417 | .583 | .750 | .469 | .439 | .506 | .217 | .176 |
| RRF | 10/20 | .750 | .500 | .667 | .750 | .458 | .475 | .512 | .267 | .176 |
| Dense + CE | 10 | .750 | .667 | .667 | .750 | .380 | .425 | .456 | .267 | .176 |
| RRF + CE | 10 | .750 | .583 | .667 | .750 | .380 | .418 | .449 | .267 | .176 |
| Dense + CE | 20 | .833 | .583 | .667 | .667 | .361 | .418 | .418 | .267 | .148 |
| RRF + CE | 20 | .750 | .583 | .667 | .667 | .361 | .418 | .418 | .267 | .148 |

Q04 has two verified anchors in PaperQA chunk 11, pages 4–5. BM25 ranks
it 21st and dense 25th, confirmed by exact cosine and a separate depth-30
query. CE never saw it. Q02's first gold hit fell from fused rank 6 to 9
or 14. Q01 and Q06 improved, Q03 regressed and Q05's second fused hit fell
from 3 to 4. No case for enabling CE by default on this pilot.

Depth-20 RRF + CE warm total P50/P95 was 1039/1153 ms vs RRF 100/117 ms.
An unexplained 1016 s dense depth-10 observation distorted the first timing
run. Independent repeat P50/P95 was 58/82 ms. All 36 repeated rankings
matched. Dense query hashes matched across processes and both direct dense
workers returned the exact cosine top sets. Phase 3.2 variation did not
recur and its cause remains unresolved. REL-001 remains open.

`python -m pytest backend/tests/test_bm25.py backend/tests/test_hybrid.py backend/tests/test_reranker.py -q`
passed 25 offline tests including 10 new cases in backend/tests/test_reranker.py.
`python -m pytest backend/tests -q -rs --tb=short` passed 205 with four
disposable database skips (one migration and three restart). Cached real
model inference was verified separately. No learning completion assumed.

### Phase 3.4 verification

The planner and retriever in backend/app/agents/stages.py retain ResearchState.question.
Conversation service still forwards the current question. The Groq answer prompt
is for grounded generation. No changes to those paths. The opt-in rewrite_query
in backend/app/retrieval/query_rewriting.py returns the original question,
a context-prefixed retrieval query or clarification, and unchanged scope.
Rules consider six messages, one user topic up to 320 characters and a title
or filename up to 180 characters. Assistant prose is excluded. The optional
selector can only return a bounded user-turn index. Failure asks for clarification.
No LLM is configured for rewriting.

`python -m evaluation.scripts.evaluate_rewriting` used the separate
evaluation/datasets/conversation_rewriting_v1.json and saved raw runs to
evaluation/results/conversation_rewriting_v1.json. Local tokenizer counts
and rank changes were added from those saved runs. See evaluation/README.md.
The frozen pilot and mapping hashes match Phase 3.3.

| Group | Search | R@1/3/5/10 | P@5 | MRR@10 | NDCG@5 | F1@5 | Warm total P50/P95 ms |
|---|---|---|---|---|---|---|---|
| Standalone 7 | Dense | .000/.143/.286/.286 | .057 | .083 | .133 | .095 | 85/107 |
| Standalone 7 | Dense rewritten | .000/.143/.429/.429 | .086 | .119 | .194 | .143 | 84/116 |
| Standalone 7 | Hybrid | .000/.143/.429/.429 | .086 | .143 | .213 | .143 | 106/135 |
| Standalone 7 | Hybrid rewritten | .000/.143/.429/.571 | .086 | .159 | .213 | .143 | 108/134 |
| Follow-up 9 | Dense | .111/.111/.111/.444 | .022 | .147 | .111 | .037 | 78/90 |
| Follow-up 9 | Dense rewritten | .000/.333/.444/.556 | .089 | .186 | .239 | .148 | 93/105 |
| Follow-up 9 | Hybrid | .111/.111/.333/.444 | .067 | .183 | .207 | .111 | 99/109 |
| Follow-up 9 | Hybrid rewritten | .222/.444/.667/.889 | .133 | .397 | .439 | .222 | 116/125 |

Context phrase checks passed 12/12, intent proxy 17/17 and clarification
decisions 20/20 including three positives. Zero unnecessary changes among
five explicit questions. One unanswerable case and three clarifications
were excluded from retrieval. No generation or abstention claims. Mean local
embedding input rose from 11.44 to 18.81 tokens. Zero paid calls or LLM tokens.
At depth ten, hybrid follow-ups improved seven first hits and regressed W11
from rank 1 to 2. Dense W11 fell from 1 to 5. Q04 stayed unchanged, missing
at depths 10 and 20 and reaching dense rank 25 and hybrid rank 19 at depth 30.
Small hand-prepared sample, exact anchor scoring and limited grammar constrain
generalization. Keep dense default, CE disabled and rewriting opt-in.

Targeted `python -m pytest` across test_query_rewriting.py, test_bm25.py,
test_hybrid.py and test_reranker.py passed 47, including 22 new cases.
`python -m pytest backend/tests -q -rs --tb=short` passed 227 with four
disposable database skips. REL-001 remains open. No learning confirmation.

### Phase 3.5 configuration and review

The existing retrievers, rewrite rules, reranker and evaluation utilities were
inspected before the comparison. `backend/app/retrieval/pipeline.py` adds
RetrievalConfig and retrieve for one selected paper. It returns a QueryPlan,
score type, candidate count and original evidence objects. Clarifications bypass
the search. The original dense API and application paths remain unchanged.
Resolve multi-paper ambiguity before any future per-paper dispatch.

`evaluation/scripts/select_retrieval.py` reuses the existing metric functions,
frozen mappings and local models. See evaluation/README.md for exact commands.
Full ranks and timings are in evaluation/results/pilot_v1_selection.json and
evaluation/results/conversation_rewriting_v1_selection.json. Human-readable
tables are in evaluation/results/phase3_selection.md. Quality uses distinct
mapped IDs and ten retained ranks for MRR. Candidate recall includes all
returned IDs. Primary selection criteria are top-five quality and warm latency.

**Recommended development configuration** Conditional rewriting with hybrid
RRF, k=60, depth 10 per source, final five and CE off. No production switch.
Phases 5–6 must address ambiguity across selected papers, bounded assistant
references, source verification, confidence calibration, persistence and SSE.

| Dataset | Depth | Candidate recall | Recall@5 | MRR@10 | NDCG@5 | F1@5 | P50/P95 ms |
|---|---|---|---|---|---|---|---|
| Pilot | 10 | .750 | .667 | .458 | .475 | .267 | 68/82 |
| Pilot | 20 | .750 | .667 | .458 | .475 | .267 | 76/90 |
| Pilot | 30 | 1.000 | .667 | .458 | .475 | .267 | 67/81 |
| Conversation | 10 | .750 | .563 | .293 | .340 | .188 | 76/93 |
| Conversation | 20 | .875 | .500 | .282 | .317 | .167 | 77/119 |
| Conversation | 30 | 1.000 | .500 | .301 | .317 | .167 | 71/82 |

No unnecessary rewrites on six pilot or five explicit conversation controls.
Depth-30 CE improved conversation Recall@5 to .750 but took 1712/2219 ms
and reduced pilot MRR to .361. A W07 CE call lasted 86.576 s. Its cause
is unresolved. The recorded distribution includes it. Independent CE inputs
matched hybrid candidate sets, with one order difference on W04 at depth 30.
BM25 returned only 27/26 positive candidates on W10/W12 at depth 30.

Q04/W02 never reached five. W11's general tool context shifted the dense
gold rank from 1 to 5 and fused rank from 1 to 2. W13 has a second matching
passage in chunk 12. Neither matching passage reached five under the selected
method. At depth 10 adding section openings raised conversation Recall@5
to .688 by recovering W05 and W06. W07 fell to rank 10. This exploratory
heuristic needs broader Phase 4 validation including alternative evidence.

Executed `python -m evaluation.scripts.select_retrieval` and
`python -m evaluation.scripts.select_retrieval --analyze-only` in the project
environment. All 36 configuration and depth comparisons replayed with
consistent metrics. A separate live call with top_k=5 reproduced all five
ordered IDs for each of the six pilot and 16 conversation retrieval questions.
Depth-10/20 pilot quality agreed with Phase 3.3 and comparable depth-10
conversation results agreed with Phase 3.4 to floating-point precision.
Targeted retrieval and evaluation tests passed 98. Full regression passed
240, failed zero and skipped one migration and three restart tests requiring
disposable PostgreSQL databases. Exact commands are in evaluation/README.md.
REL-001 remains open. Learning status unchanged.

**Cleanup review** Keep the five retrieval modules, corresponding tests, seven
Phase 3 evaluation utilities and prepared dataset. Keep the paired, live and
selection snapshots as experiment records. Treat repeat_dense_timing.py
and its result as the incident reproduction, not the primary comparison.
Retain the earlier untracked baseline 1797066522 and both academic PDFs
locally alongside the excluded pilot_v1_reranking_dense_repeat.json.
The historical map_evidence.py embeds database IDs and overwrites the mapping.
Prefer the current frozen validation path. Revisit duplicated evaluator setup,
legacy metric helpers in tests and corpus filename casing before portability
work. Avoid changing earlier reproduction scripts during selection.

## Phase Status Summary

| Phase | Status | Notes |
|-------|--------|-------|
| Phase 3: Retrieval engineering | ☑ **Accepted for development** | Five units complete. Dense remains the application default. Phase 4 is next. |
| Phase 1: Repository & Architecture Audit | ✅ **Accepted** | Two disconnected research paths identified (Conversation API vs LangGraph), no conversation context in RAG, missing user_id, paper filtering works, empty paper bug found |
| Phase 2.1: Environment & Backend Baseline Startup | ✅ **Accepted** | PostgreSQL 17 running (Docker, persistent volume), FastAPI healthy, Alembic at head (f1a2b3c4d5e6), Chroma collection empty but configured, 151 tests pass |
| Phase 2.2: PDF Ingestion & Indexing Verification | ✅ **Accepted** | Successfully ingested 15-page PDF (113KB), 33 chunks generated, 768-dim embeddings, PostgreSQL↔Chroma consistency verified (33/33 IDs match), all ingestion tests pass |
| Phase 2.3: Dense Retrieval Verification | ✅ **Accepted** | Retrieval flow inspected, paper filtering confirmed, 4 test queries executed with latency/similarity recorded, empty paper root cause identified, all retrieval tests pass |
| Phase 2.4: Grounded Answer Generation, Citation Correctness & Abstention Verification | ✅ **Accepted** | DEF-001 fixed with regression test, answer generation flow inspected, 6 question types verified, citation correctness confirmed, abstention logic validated, all tests pass |
| Phase 2.5: Reproducible Dense Retrieval Baseline Evaluation | ✅ **Accepted** | Two academic PDFs ingested (QASPER, PaperQA), gold evidence mapped, retrieval evaluation executed with correct denominators, cross-paper isolation verified, generation evaluation complete (100% answerability accuracy, 100% citation validity), library cleanup completed (7 papers removed), all 180 tests pass |

---

## Phase 2.5 — Baseline Evaluation Results (Corrected)

### 1. Corpus Ingestion (TASK 3)

**QASPER Paper:**
- Paper ID: `174197a6-3a61-40de-a554-39b96c6b9ca3`
- Filename: `qasper.pdf` (12 pages)
- SHA-256: `b15b4378988ed4e553dd312eaf334411abcf1fb28c53b846d360435eb55cd193` ✅ matches pilot_v1.json
- Chunks: 42
- Sections detected: Abstract, 1 Introduction, 4.4 Results, 5 Experiments, 5.2 Results, 6 Related Work, 7 Conclusion, References
- Embedding: BAAI/bge-base-en-v1.5, 768-dim
- Ingestion time: ~16s

**PaperQA Paper:**
- Paper ID: `a85c69e3-9358-469c-9244-d878e4108260`
- Filename: `paperqa.pdf` (20 pages)
- SHA-256: `6b31783222422e0e5d1338df97dc0d833ed1dc8a998af2867eecfe009146689b` ✅ matches pilot_v1.json
- Chunks: 63
- Sections detected: ABSTRACT, 1 INTRODUCTION, 2 RELATED WORKS, 3.1 PAPER QA, 3.2 TOOLS, 4 THE LITQA DATASET, 5 EXPERIMENTS, 5.1 EXPERIMENTAL DETAILS, 5.2 RESULTS, 6 LIMITATIONS, 7 CONCLUSION, REPRODUCIBILITY STATEMENT, ETHICS STATEMENT, REFERENCES, A.1-A.4, B, C.1-C.2, D, E, F, G.1-G.2
- Embedding: BAAI/bge-base-en-v1.5, 768-dim
- Ingestion time: ~24s

**Library State (Post-Cleanup):**
- Total papers: 2 (QASPER, PaperQA)
- Total chunks: 105 (42 + 63)
- Chroma total: 105 vectors (42 + 63)
- PostgreSQL↔Chroma consistency: ✅ verified (IDs match, page metadata match)

**Removed Papers (7):**
- test_paper (cac4492b...) — failed, 0 chunks
- Test Plan (0e07f652...) — indexed, 33 chunks, 2 research runs (deleted with dependent runs)
- Empty Test (44a8cbf7...) — failed, 0 chunks
- 4× blank PDFs — indexed/failed, 0 chunks each

### 2. Cross-Paper Retrieval Isolation (TASK 3)

| Query | Target Paper | Result |
|-------|--------------|--------|
| "How does PaperQA retrieve evidence?" | QASPER | 5 chunks, all from QASPER ✅ |
| "How many questions in QASPER?" | PaperQA | 5 chunks, all from PaperQA ✅ |

**Conclusion:** Paper filtering works correctly at both Chroma (`where={"paper_id":...}`) and SQL (`Chunk.paper_id == paper_id`) layers.

### 3. Gold Evidence Mapping (TASK 4)

**Mapping Results:** All 17 gold evidence items across 8 single-paper answerable questions successfully resolved to stored chunks.

| Question | Gold Items | Resolved | Anchor Verification |
|----------|------------|----------|---------------------|
| Q01 | 1 | ✅ 1 | Text anchor "5,049 questions over 1,585" → chunk 5 (pages 1-2) — numbers confirmed, exact phrase differs due to OCR ligatures |
| Q02 | 2 | ✅ 2 | Both anchors found in chunks 8, 9 (pages 2-3, section 2.2) ✅ |
| Q03 | 1 | ✅ 1 | Anchor "Evaluation metrics" found in chunk 15 (page 5, section 4.1) ✅ |
| Q04 | 2 | ✅ 2 | Both "with maximal marginal relevance search" and "sorted by score" in chunk 11 (pages 4-5) ✅ |
| Q05 | 2 | ✅ 2 | "69.5%" and "66.8%" in chunks 20, 19 (pages 7, 6) ✅ |
| Q06 | 1 | ✅ 1 | "For context irrelevance only" in chunk 23 (page 8, Table 4) ✅ |
| Q07 | 2 | ✅ 2 | "entire papers" (chunk 6) and "LitQA thus evaluates" (chunk 14) ✅ |
| Q08 | 3 | ✅ 3 | All three anchors found in chunks 9, 10, 12 ✅ |
| Q09 | 0 | N/A | Unanswerable — no gold evidence expected |
| Q10 | 0 | N/A | Unanswerable — no gold evidence expected |

**Mapping saved:** `evaluation/results/gold_evidence_mapping.json`

### 4. Retrieval Evaluation Results (TASK 5, 7) — **CORRECTED**

**Dataset:** 10 questions (6 single-paper answerable, 1 single-paper unanswerable, 2 multi-paper answerable, 1 multi-paper unanswerable)

**Retrieval Configuration:** top_k=10, cosine similarity, BAAI/bge-base-en-v1.5

**Retrieval Metrics (6 single-paper answerable questions with gold evidence):**

| Metric | Value |
|--------|-------|
| Recall@1 | 0.0833 |
| Recall@3 | 0.1667 |
| Recall@5 | 0.4167 |
| Recall@10 | 0.4167 |
| MRR | 0.2639 |
| Precision@1 | 0.1667 |
| Precision@3 | 0.1111 |
| Precision@5 | 0.1333 |
| Precision@10 | 0.0667 |

**Evidence Metrics (6 single-paper answerable questions):**

| Metric | Value |
|--------|-------|
| Evidence Precision | 0.0667 |
| Evidence Recall | 0.4167 |
| Evidence F1 | 0.1149 |

**Latency (cold/warm):**
- Cold (model load): ~7-30s (embedding model loading)
- Warm: ~1.6-28s (varies by paper size)

**Multi-paper questions (3):** Q07, Q08, Q10 — marked unsupported by Simple RAG (requires LangGraph multi-paper path)

**Single-paper unanswerable (1):** Q09 — excluded from retrieval recall calculations

**Results saved:** `evaluation/results/retrieval_baseline_fixed_1797082168.json`

### 5. Generation Evaluation Results (TASK 2)

**Supported Questions:** 7 (6 single-paper answerable + 1 single-paper unanswerable)

**Unsupported Questions:** 3 (Q07, Q08, Q10 — multi-paper)

| Metric | Value |
|--------|-------|
| Answerability Accuracy | 1.0000 (7/7) |
| Citation Validity Rate | 1.0000 |

**Per-Question Results:**

| QID | Type | Expected | Actual | Answerable | Latency (E2E) | Key Evidence |
|-----|------|----------|--------|------------|---------------|--------------|
| Q01 | Direct factual | ✅ | ✅ | True | 841ms | E1(13-14), E2(1-2) |
| Q02 | Semantic | ✅ | ✅ | True | 14.5s | E1(12), E2(10) |
| Q03 | Semantic | ✅ | ✅ | True | 19.7s | E1(12-13), E2(1-2) |
| Q04 | Direct factual | ✅ | ✅ | True | 13.6s | E1(4-5), E2(4) |
| Q05 | Direct factual | ✅ | ✅ | True | 17.4s | E1(6-7), E2(6) |
| Q06 | Direct factual | ✅ | ✅ | True | 16.9s | E1(8), E2(8) |
| Q09 | Unanswerable | ❌ | ❌ | False | 18.0s | Semantic abstention |
| Q07 | Multi-paper | ✅ | SKIP | — | — | Unsupported |
| Q08 | Multi-paper | ✅ | SKIP | — | — | Unsupported |
| Q10 | Multi-paper + unanswerable | ❌ | SKIP | — | — | Unsupported |

**Partially Answerable Test:**
- Query: "How many questions in QASPER, and GPT-4 training cost?"
- Result: Correctly abstained (`answerable=False`) — evidence has QASPER count but not GPT-4 cost

**Results saved:** `evaluation/results/generation_baseline_1797082394.json`

### 6. Additional Verification (TASK 8)

**DEF-001 Caller Failure Semantics (Verified at Upload API):**
- Empty document → `count=0`, `paper.index_status="failed"`, `paper.index_error="No extractable text found in PDF"` ✅
- Upload API returns `indexing_status: "failed"`, `indexing_error: "No extractable text found in PDF"` ✅

**Partially Answerable Question Regression:**
- Query: "What is the RRF score?" on QASPER paper
- Result: `answerable=False`, `abstention_reason="The supplied paper does not contain information needed to answer this question."` ✅

**Section Extraction Quality:**
- QASPER: 8 sections detected (Abstract, 1 Introduction, 4.4 Results, 5 Experiments, 5.2 Results, 6 Related Work, 7 Conclusion, References)
- PaperQA: 24 sections detected (ABSTRACT, 1 INTRODUCTION, 2 RELATED WORKS, 3.1 PAPER QA, 3.2 TOOLS, 4 THE LITQA DATASET, 5 EXPERIMENTS, 5.1 EXPERIMENTAL DETAILS, 5.2 RESULTS, 6 LIMITATIONS, 7 CONCLUSION, REPRODUCIBILITY STATEMENT, ETHICS STATEMENT, REFERENCES, A.1-A.4, B, C.1-C.2, D, E, F, G.1-G.2)
- Minor OCR artifacts in PaperQA section names (e.g., "I NTRODUCTION") — structure correctly detected

**Metric Unit Tests:** Existing tests cover empty, partial, full, duplicate retrieval; no gold evidence cases handled in `test_empty_retrieval_abstains_without_generating` ✅

**Full Regression Suite:**
```
152 passed, 4 skipped (note_chunk_migration, 3 process_restart_integration)
```

### 7. Unsupported Capabilities (TASK 6)

| Question | Reason | Action |
|----------|--------|--------|
| Q07: QASPER vs LitQA comparison | `requires_multi_paper=true` | Retained in dataset, marked unsupported |
| Q08: QASPER vs PaperQA evidence handling | `requires_multi_paper=true` | Retained in dataset, marked unsupported |
| Q10: Population of Japan | `requires_multi_paper=true` + unanswerable | Retained in dataset, marked unsupported |

**Coverage:** 7/10 questions executable (70%), 3/10 unsupported (30%)

---

## Phase 2 Exit-Criteria Assessment

| Criterion | Status | Notes |
|-----------|--------|-------|
| Ingestion, retrieval, reranking evaluated | ⚠️ Partial | Dense retrieval evaluated; BM25/RRF/reranking deferred to Phase 3 |
| All seven stages run with valid state | ✅ | LangGraph workflow verified in Phases 2.3-2.4 |
| Backend checkpoint works without blocking | ✅ | Human checkpoint triggers on weak evidence |
| Citations map to valid paper/page/passage | ✅ | Verified in Phase 2.4 (100% citation validity) |
| Insufficient-evidence questions handled | ✅ | `no_evidence`, `low_similarity`, semantic abstention all work |
| Runs/messages/traces survive restart | ✅ | Verified in Phase 1 process restart tests |
| Library contains exactly 2 papers, retrievable, chunks intact | ✅ | QASPER (42 chunks) + PaperQA (63 chunks) = 105 chunks, 105 Chroma vectors |
| 7 unnecessary papers removed cleanly | ✅ | 7 papers removed, dependent runs/citations/evidence cleaned, PDFs deleted |
| User-owned persistent conversation history | ⚠️ Deferred | Phase 5-6 (conversation persistence integration) |
| Access isolation verified | ⚠️ Deferred | Phase 9 (auth + ownership) |
| All nine sections work | ⚠️ Partial | Sections 1-2, 4-6 verified; 3, 7, 8, 9 deferred |
| Deployed and smoke-tested | ⚠️ Deferred | Phase 9 |

---

## Outstanding Defects & Blockers

| ID | Description | Severity | Phase | Status |
|----|-------------|----------|-------|--------|
| DEF-002 | Section metadata not extracted for non-academic PDFs | Low | 2.2 | **By design** (requires recognizable headings) |
| BLK-001 | Process restart integration tests (3) skipped — need dedicated test PostgreSQL | Medium | 1/5/6 | **Blocked** (requires `RESEARCHSHASTRA_RESTART_TEST_DATABASE_URL`) |
| BLK-002 | Note chunk migration test skipped — needs fixture | Low | 2 | **Blocked** |
| REQ-001 | Cross-paper retrieval isolation test | Medium | 2.4 | **Completed** ✅ |
| PERF-001 | Embedding model cold-start latency (30s timeouts during evaluation) | Medium | 2.5 | **Known** — model loads per request due to process isolation; fix in Phase 3/6 |
| REL-001 | Concurrent trace writes sometimes store duplicate events, four rows instead of three | Open | 5–6 | test_postgres_concurrent_trace_writes_reconcile_sequences failed intermittently during 3.1. Investigate idempotency with independent sessions. A passing retry does not close this defect. |

---

## Build & Learning Tracker

| Phase | Topic / Subtopic | Build | Learn | Source |
|-------|------------------|-------|-------|--------|
| 1 | Repository audit, two-path discovery | ✅ | ✅ | AUDIT_REPORT.md G1 |
| 1 | Data model: user_id, conversation, message, run | ✅ | ✅ | AUDIT_REPORT.md G5 |
| 2.1 | PostgreSQL, Chroma, FastAPI startup | ✅ | ✅ | Verified |
| 2.2 | PDF ingestion, chunking, embedding, indexing | ✅ | ✅ | Verified |
| 2.2 | Empty paper bug fix (DEF-001) | ✅ | ✅ | indexing_service.py |
| 2.3 | Dense retriever implementation | ✅ | ✅ | retriever.py |
| 2.3 | Query embedding, Chroma query, similarity | ✅ | ✅ | Verified |
| 2.3 | Paper filtering (Chroma + SQL) | ✅ | ✅ | Verified |
| 2.4 | Answer generation flow (Groq, prompts, JSON) | ✅ | ✅ | answer_service.py |
| 2.4 | Citation construction & correctness | ✅ | ✅ | citation_service.py |
| 2.4 | Abstention logic (no_evidence, low_sim, semantic) | ✅ | ✅ | research_service.py |
| 2.5 | Academic corpus ingestion (QASPER, PaperQA) | ✅ | ✅ | Verified |
| 2.5 | Gold evidence mapping (text anchors → chunks) | ✅ | ✅ | map_evidence.py |
| 2.5 | Retrieval metrics (Recall@K, MRR, Evidence F1) | ✅ | ✅ | evaluate_retrieval_fixed.py |
| 2.5 | Cross-paper retrieval isolation | ✅ | ✅ | Verified |
| 2.5 | Unsupported capability handling | ✅ | ✅ | Documented |
| 2.5 | Generation evaluation (answerability, citations) | ✅ | ✅ | evaluate_generation.py |
| 2.5 | DEF-001 upload API verification | ✅ | ✅ | def001_test.py |

---

## Next Smallest Task (Pending Approval)

Phase 4 is the next implementation phase. Await separate approval before starting document and evidence evaluation.

---

## Git Status

```
Branch: main
Commit: 6a12feb (chore: complete ResearchShastra foundation audit)
Modified: 9 files (checkpointer.py, trace_service.py, test_checkpointer_lifecycle.py, test_langgraph_workflow.py, requirements.txt, indexing_service.py, test_indexing_service.py, test_upload_indexing_integration.py, backend/app/routers/papers.py)
New Files: 
- backend/tests/test_evaluation_metrics.py (28 unit tests for metrics)
- docs/planning/RESEARCHSHASTRA-CONSOLIDATED-COMPLETION-PLAN.md
- docs/planning/RESEARCH_CHAT_ADDENDUM.md
- docs/architecture/AUDIT_REPORT.md
- evaluation/scripts/evaluate_retrieval.py (renamed from evaluate_retrieval_fixed.py)
- evaluation/scripts/evaluate_generation.py
- evaluation/scripts/ingest_academic.py
- evaluation/scripts/map_evidence.py
- evaluation/README.md
- evaluation/results/gold_evidence_mapping.json
- evaluation/results/retrieval_baseline_fixed_*.json
- evaluation/results/generation_baseline_*.json
- cleanup_library.py (cleanup script)
Removed Files:
- evaluation/scripts/evaluate_baseline.py
- evaluation/scripts/evaluate_retrieval.py (obsolete)
- evaluation/scripts/verify_generation.py
- evaluation/scripts/check_papers.py
- evaluation/scripts/check_q01.py
- evaluation/scripts/check_refs.py
- evaluation/scripts/def001_test.py (integrated into test_indexing_service.py)
```

---

## Phase 2 Exit-Criteria Assessment

| Criterion | Status | Notes |
|-----------|--------|-------|
| Ingestion, retrieval, reranking evaluated | ⚠️ Partial | Dense retrieval evaluated; BM25/RRF/reranking deferred to Phase 3 |
| All seven stages run with valid state | ✅ | LangGraph workflow verified in Phases 2.3-2.4 |
| Backend checkpoint works without blocking | ✅ | Human checkpoint triggers on weak evidence |
| Citations map to valid paper/page/passage | ✅ | Verified in Phase 2.4 (100% citation validity) |
| Insufficient-evidence questions handled | ✅ | `no_evidence`, `low_similarity`, semantic abstention all work |
| Runs/messages/traces survive restart | ✅ | Verified in Phase 1 process restart tests |
| Library contains exactly 2 papers, retrievable, chunks intact | ✅ | QASPER (42 chunks) + PaperQA (63 chunks) = 105 chunks, 105 Chroma vectors |
| 7 unnecessary papers removed cleanly | ✅ | 7 papers removed, dependent runs/citations/evidence cleaned, PDFs deleted |
| User-owned persistent conversation history | ⚠️ Deferred | Phase 5-6 (conversation persistence integration) |
| Access isolation verified | ⚠️ Deferred | Phase 9 (auth + ownership) |
| All nine sections work | ⚠️ Partial | Sections 1-2, 4-6 verified; 3, 7, 8, 9 deferred |
| Deployed and smoke-tested | ⚠️ Deferred | Phase 9 |

---

*Phase 2 complete. Baseline dense retrieval evaluation executed with correct denominators. Generation evaluation complete (100% answerability accuracy, 100% citation validity). DEF-001 fixed and verified at upload API. Library cleaned (7 papers removed, 2 papers retained). All 180 tests pass. Ready for Phase 3 approval.*

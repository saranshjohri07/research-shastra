# ResearchShastra Evaluation Scripts

Run commands from the repository root. For the current comparison, see
[Phase 3.5](#phase-35-retrieval-configuration-selection). The earlier
sections document historical experiments. Keep the frozen inputs, existing
index and historical results intact when comparing configurations.

## Corpus and historical Phase 2 evaluation

- The local PDF corpus lives in `evaluation/corpus/`. Use `qasper.pdf` and
  `paperqa.pdf` (the existing Windows file is `paperQA.pdf`). Match the
  SHA-256 values in `evaluation/datasets/pilot_v1.json`. Keep PDFs outside
  the proposed commit pending redistribution review.
- `evaluation/scripts/ingest_academic.py` uploads the PDFs.
  `evaluation/scripts/map_evidence.py` contains original database IDs and
  overwrites `evaluation/results/gold_evidence_mapping.json`. These are
  historical setup utilities. Do not run them against the frozen evaluation
  workspace. A fresh import may change paper and chunk IDs.
- Phase 2 required a running local API and Groq credentials for generation.
  The HTTP benchmark times the whole request. Its historical reference
  `retrieval_baseline_fixed_1797082168.json` includes two 30-second timeouts.
  Phase 3 uses direct retrieval and no generation. Keep all previous HTTP
  baseline files separate from the new direct comparisons.

For historical HTTP evaluation with the existing corpus and a configured
generation provider, run PostgreSQL and the local API first.

```powershell
docker compose start postgres
.venv/Scripts/python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

From a second terminal, the historical commands are

```powershell
.venv/Scripts/python.exe -m evaluation.scripts.evaluate_retrieval
.venv/Scripts/python.exe -m evaluation.scripts.evaluate_generation
.venv/Scripts/python.exe -m pytest backend/tests/test_indexing_service.py -k empty_pdf
```

## Phase 3.1 paired retrieval benchmark

From the repository root with the original indexed PostgreSQL and Chroma corpus,
the frozen gold mapping and cached BGE model, run in PowerShell

```powershell
docker compose start postgres
$env:HF_HUB_OFFLINE="1"
.venv/Scripts/python.exe -m evaluation.scripts.compare_bm25
.venv/Scripts/python.exe -m pytest backend/tests -q -rs --tb=short
```

The benchmark refreshes `evaluation/results/pilot_v1_dense_vs_bm25.json`.
It checks Q01–Q06 and mapped IDs, records input hashes and times one top-10
call per question after one Q01 warm-up per method. Database reads and scoring
are included. HTTP and generation are excluded. Compare latency only within
this run. Precision divides by K. Evidence-F1 combines mean evidence precision
and recall over returned chunks. The Phase 2 HTTP evaluator is `evaluate_retrieval.py`.

## Phase 3.2 retrieval-only comparison

Run from the project root with the original PostgreSQL and Chroma indexes,
cached BGE model and saved Phase 2 and 3.1 artifacts. No API server or LLM is used.

```powershell
docker compose start postgres
$env:HF_HUB_OFFLINE="1"
$env:HF_HUB_DISABLE_PROGRESS_BARS="1"
.venv/Scripts/python.exe -m evaluation.scripts.compare_rrf
.venv/Scripts/python.exe -m pytest backend/tests/test_hybrid.py backend/tests/test_bm25.py -q
.venv/Scripts/python.exe -m pytest backend/tests -q -rs --tb=short
```

The script refreshes `evaluation/results/pilot_v1_rrf.json`. It records input hashes,
parameters, top-ten rankings, source scores and ranks for fused hits, raw timings,
per-question metrics and relevant chunk IDs unique to each source at each cutoff.
Standalone scores use the existing similarity field. Hybrid results keep the two
original scores separate from the rank sum. No cosine cutoff is applied.

Each method runs sequentially in its own fresh Python worker. Cold time is one
first Q01 search including first database checkout and lazy initialization after
imports. OS and database caches are not cleared. Warm P50 and P95 use inclusive
linear interpolation over ten passes of Q01 through Q06 (60 calls per method).
Timing stops before serialization. Hybrid includes both searches plus fusion.
The dataset, mapped IDs and ranking stability across warm calls are checked.
Quality is computed once per question using the Phase 2 functions at 1/3/5/10.
MRR and evidence metrics use the first ten results. Evidence-F1 is the harmonic
mean of macro evidence precision and recall.

The historical replay uses `retrieval_baseline_fixed_1797082168.json` and
`pilot_v1_dense_vs_bm25.json`. The HTTP script requested ten despite the static
fingerprint of five. Q03 and Q06 exceeded its 30-second timeout. The HTTP
duration includes generation and cannot be decomposed from saved values.
Use the direct dense run as the retrieval comparison baseline.

Fresh dense processes produced slightly different candidate orders in this pilot.
For paired quality, `methods.rrf.rows` and `metrics` replay fuse_rrf on the exact
saved standalone lists. Independently measured hybrid rankings and quality are
in `timed_rows` and `timed_metrics`. Hybrid latency always measures the full live
search. The saved lists allow exact fusion replay even if a new search differs.

## Phase 3.3 local cross-encoder

Use the same indexed corpus and BGE cache as Phase 3.2. Install no additional
packages. Run from the repository root with PostgreSQL available. The first
command caches the pinned MiniLM files outside the repository. Skip it when
already cached. Run it before setting offline mode.

```powershell
.venv/Scripts/python.exe -c "from huggingface_hub import snapshot_download; from backend.app.retrieval.reranker import MODEL, REVISION; snapshot_download(MODEL,revision=REVISION,allow_patterns=['*.json','*.txt','model.safetensors'],ignore_patterns=['*/*'])"
$env:HF_HUB_OFFLINE="1"
$env:HF_HUB_DISABLE_PROGRESS_BARS="1"
$env:OMP_NUM_THREADS="6"
.venv/Scripts/python.exe -m evaluation.scripts.benchmark_reranking
.venv/Scripts/python.exe -m evaluation.scripts.analyze_reranking
.venv/Scripts/python.exe -m evaluation.scripts.repeat_dense_timing
.venv/Scripts/python.exe -m pytest backend/tests/test_bm25.py backend/tests/test_hybrid.py backend/tests/test_reranker.py -q
.venv/Scripts/python.exe -m pytest backend/tests -q -rs --tb=short
```

Each command refreshes only its own Phase 3.3 result. Preserve a copy before
repeating if comparing runs. These scripts do not ingest, generate answers or
change the frozen questions and mappings.

- `pilot_v1_reranking_live.json` saves five independent worker runs. Each
  measures a first Q01 call at depth 20, then three warm Q01–Q06 passes at
  20 and 10, warming the second depth separately. The first call includes
  lazy loads after imports. Database and OS caches persist. Timings exclude
  serialization. Rerank time includes pair preparation, batched prediction
  and sorting. Total time includes retrieval. Inclusive P50/P95 are computed
  independently over 18 warm samples per method and depth.
- `pilot_v1_reranking.json` records the raw file hash, paired rankings, live
  metrics, per-question gold positions, deduplicated counts and exact cosine
  diagnostic. Analysis alone reuses the first saved warm dense and BM25
  lists, restores passages by ID and verifies their hashes. RRF uses k=60
  over both lists at the specified depth. The first 10 or 20 unique fused
  hits form the paired hybrid pool. Dense and hybrid reranking preserve
  their respective candidate sets. All ranks are retained, even though
  reranked_search defaults to five outputs. Dense-only similarity is the
  original cosine score. BM25-only similarity is lexical. Fused candidates
  store both scores and ranks where present. CE scores are raw logits.
- `pilot_v1_reranking_dense_repeat.json` independently repeats dense timing
  and verifies Q04 at depth 30. The initial depth-10 run included a 1,016 s
  outlier. Both runs are retained. Use the repeat for typical timing estimates.

Candidate recall counts all distinct mapped chunks present in each full pool.
Recall, precision and reciprocal rank use the Phase 2 calculator with MRR
truncated at ten. Precision divides by K. Binary NDCG discounts each mapped
hit at rank i by 1/log2(i+1) and normalizes against all mapped gold hits up
to K. Evidence F1 combines macro evidence precision and recall separately
at five and ten. Paired scores average six questions. Live scores weight each
of the six questions equally across three passes. Model and library versions,
thread setting, input hashes, timings and all ranked IDs are in the live file.

## Phase 3.4 prepared conversation evaluation

Run from the project root with the same indexed pilot PDFs, local PostgreSQL,
Chroma and cached BGE model. The test suite uses mocked model failures. The
benchmark runs the real dense and hybrid retrievers without Groq or generation.

```powershell
$env:OMP_NUM_THREADS="6"
$env:HF_HUB_OFFLINE="1"
$env:HF_HUB_DISABLE_PROGRESS_BARS="1"
.venv/Scripts/python.exe -m evaluation.scripts.evaluate_rewriting
.venv/Scripts/python.exe -m pytest backend/tests/test_query_rewriting.py backend/tests/test_bm25.py backend/tests/test_hybrid.py backend/tests/test_reranker.py -q --tb=short
.venv/Scripts/python.exe -m pytest backend/tests -q -rs --tb=short
```

The separate `evaluation/datasets/conversation_rewriting_v1.json` contains 20
prepared examples. The script refreshes `evaluation/results/conversation_rewriting_v1.json`.
Keep a copy before comparing runs. It records messages, scopes, plans, original
queries, all rankings, passage hashes, timings, tokenizer counts, package versions,
model revision and input hashes. It never writes to pilot_v1 or the pilot mapping.

- The query function receives the current question, selected paper IDs and
  metadata, and scoped turns only. Up to six recent messages are considered.
  Only user text supplies topic hints. An oversized topic beyond 320 characters
  or a scope switch stops history traversal. The label limit is 180 characters.
  A clarification has no retrieval query. The optional index selector is unused.
- Standalone means no earlier turn is required. Three questions in that group
  rely on the selected paper metadata. Five clear questions need no context.
  The control checks cover all 20, including three clarification cases and
  one question labeled unanswerable. Intent preservation is a mechanical proxy
  requiring the original wording as a suffix and the annotated context phrase
  where specified. It is not human semantic validation. The unanswerable case
  checks question preservation only. No abstention or answer accuracy is measured.
- Seven answerable standalone and nine answerable follow-ups enter retrieval.
  Anchors were chosen from PDF text before evaluation. PDF hashes and physical
  pages are checked, then matching indexed chunks on that page are sorted by
  index and ID. The earliest match supplies the canonical ID. All matches are
  logged. Alternative relevant passages may go uncredited. Pilot Q04 must map
  to the same chunk as W02. Depths 20 and 30 are separate Q04 diagnostics.
- Dense and hybrid searches use ten candidates per source, RRF k=60 and no
  reranking. After warm-up, three passes rotate method order. Rankings must
  remain stable. Each eligible question contributes once to quality metrics.
  Phase 3.3 metrics apply, with rank changes based on the first gold hit and
  misses treated as rank 11. Timings pool all passes. Total includes query
  preparation and retrieval, excluding serialization, generation and evaluation.
  Token counts use the cached BGE tokenizer including special tokens. No paid
  LLM tokens are consumed. CPU and electricity costs are not estimated.

## Phase 3.5 retrieval configuration selection

Use the same indexed PostgreSQL and Chroma snapshot, original PDFs and cached
BGE and MiniLM revisions as Phases 3.3–3.4. The conversation result from 3.4
is required to check its frozen mapping. No API server, ingestion or LLM calls
are needed. Run from the repository root in PowerShell.

```powershell
docker compose start postgres
$env:OMP_NUM_THREADS="6"
$env:HF_HUB_OFFLINE="1"
$env:HF_HUB_DISABLE_PROGRESS_BARS="1"
.venv/Scripts/python.exe -m evaluation.scripts.select_retrieval
```

This command refreshes the two selection JSON files, saving each completed
configuration. A run is complete only after all six methods finish for both
datasets and the verification step succeeds. To replay metrics and both section
checks on the existing indexed snapshot without querying models again, run

```powershell
.venv/Scripts/python.exe -m evaluation.scripts.select_retrieval --analyze-only
```

### Results and interpretation

- [Phase 3 measurement tables](results/phase3_selection.md) summarize the recorded
  run, including every depth, cold and warm timings and per-question gold ranks.
- [Pilot comparison](results/pilot_v1_selection.json) uses only Q01–Q06.
  [Conversation comparison](results/conversation_rewriting_v1_selection.json)
  uses 16 answerable questions with 20 separate rewrite controls. Keep the
  cohorts separate. The original Phase 3.3 and 3.4 results remain historical
  checks, including the dense plus CE trial and the original rewrite decisions.
- The runner uses the same single-paper retrieval entry point for all methods.
  The outer config describes defaults. Each depth's config overrides both
  candidate depth and returned count to retain the full ranking. Slice the
  first five for final evidence metrics. CE reranks the same unique IDs, so
  full-pool recall equals pre-CE recall. Its original positions are saved.
- One worker per method per cohort, one fresh-process first call after imports
  at depth 20, then three warm passes per depth in order 20, 10 and 30. Warm
  timings cover preparation, retrieval and optional scoring before serialization.
  Percentiles use inclusive interpolation. Filesystem and database caches are
  shared. Compare distributions rather than interpreting one cold call as a
  hardware-independent estimate. Warm ID order must agree on all three passes.
- The offline section sort recognizes broad intents from the original question,
  normalizes broken heading spacing and favors abstract/introduction,
  methodology/experimental or conclusion/results labels in the existing pool.
  The second probe takes one opening chunk per matching heading family from
  the entire selected paper, deduplicates and preserves the original pool size.
  Both fall back to the original order when nothing matches. These diagnostics
  have no production route or live latency measurement.
- The new interface is single-paper. Resolve cross-paper ambiguity before a
  future caller dispatches individual searches. A clarification has zero hits.
  Keep the result config and score type alongside each ranking. The legacy
  BM25 field named similarity is lexical, and a cross-encoder logit is not a
  cosine confidence. Calibration and evidence gating remain integration work.

### Verification commands

```powershell
.venv/Scripts/python.exe -m pytest backend/tests/test_bm25.py backend/tests/test_hybrid.py backend/tests/test_reranker.py backend/tests/test_query_rewriting.py backend/tests/test_retrieval_pipeline.py backend/tests/test_evaluation_metrics.py backend/tests/test_research.py -q -rs --tb=short
.venv/Scripts/python.exe -m pytest backend/tests -q -rs --tb=short
```

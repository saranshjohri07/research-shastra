# ResearchShastra V2 Evaluation Report

Evaluation date: 2026-11-26 (local time, +05:30)

## Executive result

The V2 release gate is **not satisfied**. Health, paper upload/indexing, PDF retrieval for the newly uploaded evaluation paper, run history, persisted trace retrieval, and the frontend build pass. The live Continue and Flag requests each persisted one decision against the correct run/thread/checkpoint, but both graph resumes failed with `'dict' object has no attribute 'evidence_id'`. Both runs remain `running` with recovery-pending errors. The start stream also omitted `checkpoint_required` even though the persisted run contains a human interrupt, and its stage SSE sequence fields were `0`.

No application source was changed during this evaluation. No commit or push was made.

## Repository and test results

- Branch: `feature/v2-frontend`
- HEAD: `3a4e562`
- Existing modifications and untracked implementation files were present before evaluation; they were preserved. Evaluation outputs are newly added under this folder.
- `git diff --check`: exit 0.
- Backend full suite, run with `DATABASE_URL=sqlite+pysqlite:///:memory:`:
  - Command: `.\.venv\Scripts\python.exe -m pytest -v backend`
  - Result: **1 failed, 135 passed, 14 skipped**; exit 1.
  - Failure: `backend/tests/test_checkpointer_lifecycle.py::test_health_endpoint_compatibility`. The app lifespan attempted to initialize the PostgreSQL checkpointer and raised `psycopg_pool.PoolTimeout` after 30 seconds.
- Backend excluding that checkpointer-startup test:
  - Command: `.\.venv\Scripts\python.exe -m pytest -v backend -k "not health_endpoint_compatibility"`
  - Result: **135 passed, 14 skipped, 1 deselected**; exit 0.
- PostgreSQL integration, migration-upgrade, and process-restart tests:
  - Result: **14 skipped**, not executed against PostgreSQL. PostgreSQL tests require a PostgreSQL `DATABASE_URL`; restart tests require `RESEARCHSHASTRA_RESTART_TEST_DATABASE_URL` for a dedicated disposable database.
- Frontend, run from `frontend/`:
  - `npm run lint`: exit 0, no ESLint warnings or errors.
  - `npx tsc --noEmit`: exit 0.
  - `npm run build`: exit 0; production build completed for `/`, `/library`, and `/research`.

## Live API journey

| Step | Result | Evidence |
|---|---|---|
| Backend health | PASS | `GET /health` returned HTTP 200 and `{"status":"ok"}`. |
| Initial paper listing | PASS | `GET /papers` returned HTTP 200 with one record. |
| Upload/index | PASS | One local 12-page PDF uploaded once; API reported 42 chunks and `indexing_status=complete` in 31.993 seconds. The source PDF was not changed. |
| Newly uploaded PDF view | PASS | Range GET returned HTTP 206; one byte was read and discarded. |
| Existing paper PDF view | FAIL | Existing record `e9ef4b18-bd93-4445-bc18-aeba4238932e` returned HTTP 500, `Stored paper path is invalid`. |
| SSE start and checkpoint | PARTIAL | The graph persisted an interrupt and `GET /research/runs/{id}` reported `awaiting_review`, with five selected evidence records. The SSE body omitted `checkpoint_required`; stage event sequence values were zero. |
| Continue | FAIL | One `approved` decision was persisted with matching run/thread and a checkpoint ID. Resume returned an SSE error before a final answer or citation. Trace error: `'dict' object has no attribute 'evidence_id'`. |
| Unanswerable candidate | FAIL | The weather question retrieved evidence and reached human review instead of abstaining. This question has no gold label, so semantic correctness is not asserted. |
| Flag | FAIL | One `rejected` decision was persisted with matching run/thread and checkpoint ID. Resume failed with the same dictionary/object error; no flagged terminal result was observed. |
| Trace and history | PASS/PARTIAL | Run history and trace GET worked; persisted sequences were ordered and `after_sequence=3` returned later events. A legacy history row without a thread ID returned HTTP 500 from run-detail retrieval. |
| Process restart recovery | NOT RUN | Restarting the live backend could trigger recovery on the two newly persisted pending decisions. No disposable restart database was configured. |

The evidence returned for the paused Continue run referenced the newly uploaded paper ID, nonempty chunk IDs, and page ranges. No final citations were generated, so citation validity could not be evaluated.

## Latency and system behavior

Only one existing completed run had reliable persisted start/end timestamps:

- Run: `310b570d-8db2-43c6-ba95-2c36cdc8d584`
- Question: “What is the content of this paper?”
- Status: `abstained`; zero retrieved/selected evidence and zero citations.
- Latency source: persisted `ResearchRun.created_at` to `completed_at` (not a current client stopwatch): **88.105779 seconds**.
- Completed-run sample size: **n=1**. Average, median, minimum, and maximum are all 88.105779 seconds. p95 is not reported as meaningful at n=1.
- Timestamp-derived stages: planner 0.000031 s; retriever 87.852051 s; evidence gatherer 0.000033 s. These are stored trace timestamp differences, not estimates.

Two new HTTP requests were measured with a monotonic stopwatch, but neither produced a completed question:

- Answerable candidate: 0.632 s from initial SSE request to checkpoint; approved-resume request 0.667 s and failed.
- Unanswerable candidate: 0.474 s from initial SSE request to checkpoint; rejected-resume request 0.330 s and failed.

These are request-to-checkpoint and failed-resume durations, not total question latency. Browser-render latency was not measured. No token usage or price data was exposed. The traces show that the reasoner stage did not run for the historical abstention or either failed resume; embedding-model call counts were not instrumented separately.

## Quality and version comparison

No benchmark questions, gold evidence labels, reference answers, or evaluation scripts were found in the repository. Therefore:

- Recall@k, MRR, evidence precision/recall/F1: **Not measured — gold labels/benchmark missing.**
- Citation validity: **Not measured — no completed answer produced citations.**
- Correct abstention rate: **Not measured — no labeled unanswerable benchmark; the live candidate did not abstain.**
- Answer correctness/F1: **Not measured — no reference answers and no completed live answer.**
- V1 versus V2: **Pending.** No paired comparison was run because V2 did not complete; no results from different datasets or conditions were compared.

Metrics will be calculated only after a labeled benchmark exists:

- Recall@k = questions whose gold evidence appears in the top k / answerable evaluated questions.
- MRR = mean reciprocal rank of the first relevant passage, with 0 when none is retrieved.
- Evidence precision = relevant selected evidence / all selected evidence.
- Evidence recall = relevant selected evidence / all gold evidence.
- Evidence-F1 = `2 * precision * recall / (precision + recall)`.
- Citation validity = valid citations / all evaluated citations.
- Correct abstention rate = correctly abstained gold-unanswerable questions / all gold-unanswerable questions.
- Answer correctness/F1 requires an explicit reference answer and a defined evaluator; neither is available here.

## Presentation

No PowerPoint presentation file was found in the repository, so no original deck was changed or copied. Use the following replacement content when the deck is available.

### Metrics slide — replacement text

**Measured ResearchShastra V2 results (local evaluation; 1 completed historical run)**

| Measure | Result |
|---|---:|
| Completed-run latency | 88.106 s (n=1 historical run; persisted start/end timestamps) |
| p95 latency | Pending (n=1 is insufficient) |
| Upload/indexing | 12 pages, 42 chunks; 31.993 s |
| Recall@k / MRR / Evidence F1 | Not measured — gold labels missing |
| Citation validity | Pending — no completed live answer |
| Correct abstention | Pending — labeled unanswerable benchmark missing |
| V1 vs V2 | Pending — paired completed runs unavailable |

**Do not show illustrative/demo values as measured results.**

### Progress slide — replacement text

- Frontend lint, TypeScript check, and production build: **PASS**
- Backend SQLite-safe tests: **135 passed, 14 skipped**
- Full backend test run: **1 failed, 135 passed, 14 skipped** (PostgreSQL checkpointer startup timeout in health test)
- PostgreSQL concurrency, migration-upgrade, and process-restart validation: **PENDING** (disposable PostgreSQL test databases unavailable)
- Live Continue and Flag resume: **BLOCKED** (`dict`/`evidence_id` failure; runs remain recovery-pending)
- V2 release gate: **NOT SATISFIED**

## Safety and remaining blockers

The live evaluation created one paper record/upload, indexed 42 chunks, and created two research runs with one persisted decision each. The source PDF was left unchanged. Both decisions remain attached to their own persisted thread and checkpoint. The backend was not restarted, and no cleanup or deletion was performed.

Before release, investigate the checkpoint evidence decoding error and missing checkpoint SSE event/sequence values; then run the approved/rejected flows against a disposable PostgreSQL database, verify recovery after a controlled process restart, and repeat the end-to-end evaluation. Add a labeled benchmark and reference answers before reporting quality metrics or V1/V2 comparisons.

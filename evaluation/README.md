# ResearchShastra Evaluation Scripts

This directory contains evaluation scripts for the ResearchShastra system.

## Directory Structure

```
evaluation/
├── corpus/                 # PDF documents for evaluation
│   ├── qasper.pdf
│   └── paperqa.pdf
├── datasets/               # Gold standard datasets
│   └── pilot_v1.json       # Pilot evaluation dataset (10 questions)
├── scripts/                # Evaluation scripts
│   ├── evaluate_retrieval_fixed.py    # Main retrieval evaluation (correct denominators)
│   ├── evaluate_generation.py         # End-to-end generation evaluation
│   ├── map_evidence.py                # Map gold evidence to stored chunks
│   ├── ingest_academic.py             # Ingest academic corpus
│   ├── def001_test.py                 # DEF-001 regression test
│   ├── check_papers.py                # Check paper status
│   ├── check_refs.py                  # Check paper references
│   ├── check_q01.py                   # Check Q01 anchor
│   ├── check_papers.py                # Check paper status
│   ├── verify_generation.py           # Quick generation verification
│   ├── evaluate_baseline.py           # Full baseline evaluation (slow)
│   └── evaluate_retrieval.py          # Original retrieval evaluation (has denominator issues)
└── results/                # Evaluation outputs (generated)
    ├── gold_evidence_mapping.json
    ├── retrieval_baseline_fixed_*.json
    └── generation_baseline_*.json
```

## Reproducible Commands

### 1. Prerequisites
```bash
# Start PostgreSQL and FastAPI server
cd C:\Users\HP\Desktop\research-shastra
docker-compose up -d postgres
$env:PYTHONPATH="."; python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

### 2. Ingest Academic Corpus
```bash
$env:PYTHONPATH="."; python evaluation/scripts/ingest_academic.py
```
Ingests `qasper.pdf` and `paperqa.pdf` from `evaluation/corpus/`.

### 3. Map Gold Evidence
```bash
$env:PYTHONPATH="."; python evaluation/scripts/map_evidence.py
```
Maps gold evidence anchors from `pilot_v1.json` to stored chunks. Outputs `evaluation/results/gold_evidence_mapping.json`.

### 4. Run Retrieval Evaluation (Fixed Denominators)
```bash
$env:PYTHONPATH="."; python evaluation/scripts/evaluate_retrieval_fixed.py
```
Evaluates retrieval on 6 single-paper answerable questions (Q01-Q06).
Outputs `evaluation/results/retrieval_baseline_fixed_*.json`.

**Expected metrics** (baseline dense retrieval):
- Recall@1: ~0.08
- Recall@5: ~0.42
- Recall@10: ~0.42
- MRR: ~0.26
- Evidence F1: ~0.11

### 5. Run Generation Evaluation
```bash
$env:PYTHONPATH="."; python evaluation/scripts/evaluate_generation.py
```
Evaluates end-to-end RAG pipeline on 7 supported questions (6 answerable + 1 unanswerable).
Outputs `evaluation/results/generation_baseline_*.json`.

**Expected results:**
- Answerability Accuracy: 1.0 (7/7)
- Citation Validity Rate: 1.0

### 6. Run DEF-001 Regression Test
```bash
$env:PYTHONPATH="."; python evaluation/scripts/def001_test.py
```
Verifies empty PDF handling at indexing service and upload API level.

### 7. Run Full Regression Suite
```bash
$env:PYTHONPATH="."; python -m pytest backend/tests/ -v
```
Expected: 152 passed, 4 skipped (note_chunk_migration, 3 process_restart_integration)

## Environment Variables
- `PYTHONPATH=.` - Required for backend imports
- `GROQ_API_KEY` - Must be set in `.env` for LLM calls

## Output Artifacts
All results are saved to `evaluation/results/`:
- `gold_evidence_mapping.json` - Gold evidence to chunk mappings
- `retrieval_baseline_fixed_*.json` - Retrieval metrics
- `generation_baseline_*.json` - Generation metrics

## Notes
- Multi-paper questions (Q07, Q08, Q10) are unsupported by Simple RAG and marked as skipped
- Cold-start latency: ~30s (embedding model load)
- Warm query latency: ~1-30s depending on paper size
- Requires `GROQ_API_KEY` in `.env` for generation evaluation
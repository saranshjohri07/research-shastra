"""Paired retrieval-only benchmark. Run as a module from the repository root."""

import hashlib
import json
from pathlib import Path
from statistics import mean
from time import perf_counter

from sqlalchemy import select

from backend.app.config import get_settings
from backend.app.db.models import Chunk
from backend.app.db.session import SessionLocal
from backend.app.retrieval.bm25 import B, K1, bm25_search
from backend.app.retrieval.retriever import retrieve_evidence
from evaluation.scripts.evaluate_retrieval import (
    EVIDENCE_MAP_PATH, PILOT_PATH, RetrievalEvaluator,
)


def main():
    evaluator = RetrievalEvaluator()
    questions = [
        q for q in evaluator.pilot_data["questions"]
        if evaluator.is_evaluable_for_retrieval(q)
    ]
    if [q["question_id"] for q in questions] != [f"Q0{i}" for i in range(1, 7)]:
        raise ValueError("Expected the frozen Q01-Q06 cohort")

    report = {
        "sha256": {p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
                   for p in (PILOT_PATH, EVIDENCE_MAP_PATH)},
        "model": get_settings().embedding_model,
        "bm25_parameters": {"k1": K1, "b": B},
        "top_k": 10,
        "timing": "One untimed Q01 per method, then Q01-Q06 once each, in-process ms",
    }
    with SessionLocal() as db:
        for q in questions:
            pid = evaluator.paper_key_to_id[q["paper_scope"][0]]
            ids = set(db.scalars(select(Chunk.id).where(
                Chunk.paper_id == pid, Chunk.vector_status == "indexed"
            )))
            for anchor in evaluator.evidence_map[q["question_id"]]:
                if anchor.get("matched_chunk_id") and anchor["matched_chunk_id"] not in ids:
                    raise ValueError(f"Stale gold mapping for {q['question_id']}")

        for name, search in (("dense", retrieve_evidence), ("bm25", bm25_search)):
            results = []
            for q in [questions[0], *questions]:
                pid = evaluator.paper_key_to_id[q["paper_scope"][0]]
                start = perf_counter()
                hits = search(db, pid, q["question"], top_k=10)
                elapsed = (perf_counter() - start) * 1000
                if any(h.paper_id != pid for h in hits) or (name == "dense" and len(hits) != 10):
                    raise ValueError(f"Check {name} index for {pid}")
                results.append({
                    "question_id": q["question_id"], "paper_id": pid,
                    "latency_ms": elapsed,
                    "retrieved_chunks": [
                        {"chunk_id": h.chunk_id, "score": h.similarity,
                         "page_start": h.page_start, "page_end": h.page_end}
                        for h in hits
                    ],
                })
            results = results[1:]
            metrics = {
                **evaluator.compute_retrieval_metrics(results),
                **evaluator.compute_evidence_metrics(results),
                "mean_latency_ms": mean(r["latency_ms"] for r in results),
            }
            print(name, metrics)
            report[name] = {"metrics": metrics, "results": results}

    Path("evaluation/results/pilot_v1_dense_vs_bm25.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()

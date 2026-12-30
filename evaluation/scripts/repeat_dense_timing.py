"""Independent dense timing repeat and Q04 depth probe. Preserve the primary run."""

import json

from backend.app.db.session import SessionLocal
from backend.app.retrieval.retriever import retrieve_evidence
from evaluation.scripts.analyze_reranking import percentiles
from evaluation.scripts.benchmark_reranking import RAW, ROOT, worker


def main():
    raw = json.loads(RAW.read_text(encoding="utf8"))
    cases = raw["cases"]
    repeat = worker("dense", cases)
    initial = raw["methods"]["dense"]
    repeat["comparisons"] = {}
    for depth, rows in repeat["warm"].items():
        first = initial["warm"][str(depth)]
        repeat["comparisons"][depth] = dict(
            p50_p95_ms=percentiles([r["total_ms"] for r in rows]),
            max_ms=max(r["total_ms"] for r in rows),
            matching_rankings=sum(
                [c["chunk_id"] for c in a["retrieved_chunks"]] ==
                [c["chunk_id"] for c in b["retrieved_chunks"]] for a, b in zip(rows, first)),
            matching_vectors=repeat["query_vector_sha256"] == initial["query_vector_sha256"])
    _, pid, query = next(c for c in cases if c[0] == "Q04")
    with SessionLocal() as db:
        repeat["q04_dense_30"] = [h.chunk_id for h in retrieve_evidence(db, pid, query, top_k=30)]
    print(repeat["comparisons"])
    (ROOT / "pilot_v1_reranking_dense_repeat.json").write_text(
        json.dumps(repeat, indent=2)+"\n", encoding="utf8")


if __name__ == "__main__":
    main()

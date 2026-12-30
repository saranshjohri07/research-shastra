"""Measure live pipelines in isolated workers. Run analyze_reranking afterwards."""

from dataclasses import asdict
from hashlib import sha256
from importlib.metadata import version
import json
from multiprocessing import get_context
import os
from pathlib import Path
from time import perf_counter

from sqlalchemy import select

from backend.app.config import get_settings
from backend.app.db.models import Chunk
from backend.app.db.session import SessionLocal
from backend.app.retrieval.bm25 import B, K1, bm25_search
from backend.app.retrieval.embeddings import embed_texts
from backend.app.retrieval.hybrid import hybrid_search
from backend.app.retrieval.reranker import MODEL, REVISION, rerank
from backend.app.retrieval.retriever import retrieve_evidence
from evaluation.scripts.evaluate_retrieval import (
    EVIDENCE_MAP_PATH, PILOT_PATH, RetrievalEvaluator,
)

ROOT = Path("evaluation/results")
RAW = ROOT / "pilot_v1_reranking_live.json"
METHODS = ("dense", "bm25", "rrf", "dense_ce", "rrf_ce")
DEPTHS = (20, 10)
REPEATS = 3
BATCH = 8
K = 60


def digest(text):
    return sha256(text.encode()).hexdigest()


def serialize(hit):
    row = asdict(hit)
    if "source" in row:
        source = row.pop("source")
        source["source_evidence_id"] = source.pop("evidence_id")
        row = {**source, **row}
    row["text_sha256"] = digest(row.pop("text"))
    return row


def search(db, method, case, depth):
    qid, pid, query = case
    base = method.removesuffix("_ce")
    start = perf_counter()
    if base == "rrf":
        pool = hybrid_search(db, pid, query, top_k=depth, candidate_depth=depth, k=K)
    elif base == "dense":
        pool = retrieve_evidence(db, pid, query, top_k=depth)
    else:
        pool = bm25_search(db, pid, query, top_k=depth)
    retrieved = perf_counter()
    if method.endswith("_ce"):
        hits = rerank(pid, query, pool, candidate_depth=depth, top_k=depth, batch_size=BATCH)
    else:
        hits = pool
    end = perf_counter()
    rows = [serialize(h) for h in hits]
    ids = [r["chunk_id"] for r in rows]
    if len(set(ids)) != len(pool) or any(r["paper_id"] != pid for r in rows):
        raise ValueError(f"Invalid candidates for {qid}")
    return dict(question_id=qid, paper_id=pid, retrieved_chunks=rows, count=len(pool),
                retrieval_ms=(retrieved-start)*1000, total_ms=(end-start)*1000,
                rerank_ms=(end-retrieved)*1000 if method.endswith("_ce") else None)


def worker(method, cases):
    with SessionLocal() as db:
        cold = search(db, method, cases[0], DEPTHS[0])
        results = {}
        for depth in DEPTHS:
            if depth != DEPTHS[0]:
                search(db, method, cases[0], depth)
            samples = [search(db, method, case, depth)
                       for _ in range(REPEATS) for case in cases]
            results[depth] = samples
        # Record input vector hashes separately from timing for process comparisons.
        vectors = {}
        if method != "bm25":
            for qid, _, query in cases:
                vectors[qid] = digest(json.dumps(embed_texts([query])[0]))
    return dict(cold=cold, warm=results, query_vector_sha256=vectors)


def main():
    ev = RetrievalEvaluator()
    cases = [(q["question_id"], ev.paper_key_to_id[q["paper_scope"][0]], q["question"])
             for q in ev.pilot_data["questions"] if ev.is_evaluable_for_retrieval(q)]
    if [c[0] for c in cases] != [f"Q0{i}" for i in range(1, 7)]:
        raise ValueError("Unexpected pilot cohort")
    with SessionLocal() as db:
        for qid, pid, _ in cases:
            ids = set(db.scalars(select(Chunk.id).where(
                Chunk.paper_id == pid, Chunk.vector_status == "indexed")))
            for anchor in ev.evidence_map[qid]:
                if anchor.get("matched_chunk_id") and anchor["matched_chunk_id"] not in ids:
                    raise ValueError(f"Stale gold mapping for {qid}")
    config = dict(model=MODEL, revision=REVISION, device="cpu", max_tokens=512,
                  activation="identity", batch_size=BATCH, depths=DEPTHS, default_top_k=5,
                  cold_depth=DEPTHS[0], repeats=REPEATS, rrf_k=K, bm25_k1=K1, bm25_b=B,
                  embedding_model=get_settings().embedding_model,
                  threads=os.getenv("OMP_NUM_THREADS"),
                  versions={p: version(p) for p in ("sentence-transformers", "torch",
                                                    "transformers", "chromadb")},
                  sha256={p: sha256(Path(p).read_bytes()).hexdigest()
                          for p in (PILOT_PATH, EVIDENCE_MAP_PATH)})
    report = dict(config=config, cases=cases, methods={})
    with get_context("spawn").Pool(1, maxtasksperchild=1) as pool:
        for method in METHODS:
            result = pool.apply(worker, (method, cases))
            report["methods"][method] = result
            print(method, result["cold"]["total_ms"], flush=True)
    RAW.write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()

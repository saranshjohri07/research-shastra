"""Replay saved pools, evaluate paired and live retrieval, and probe dense variation."""

from collections import defaultdict
import json
from math import log2
from statistics import mean, quantiles

import numpy as np
from sqlalchemy import select

from backend.app.db.models import Chunk
from backend.app.db.session import SessionLocal
from backend.app.retrieval.bm25 import bm25_search
from backend.app.retrieval.chroma_store import get_chroma_collection
from backend.app.retrieval.embeddings import embed_texts
from backend.app.retrieval.hybrid import fuse_rrf
from backend.app.retrieval.reranker import MODEL, REVISION, rerank
from backend.app.retrieval.retriever import RetrievedEvidence
from evaluation.scripts.benchmark_reranking import RAW, ROOT, METHODS, digest, serialize
from evaluation.scripts.compare_rrf import ids
from evaluation.scripts.evaluate_retrieval import RetrievalEvaluator


def relevant_ranks(row, gold):
    return [i for i, cid in enumerate(ids(row), 1) if cid in gold[row["question_id"]]]


def ndcg(ranks, n_gold, k):
    ideal = sum(1 / log2(i + 1) for i in range(1, min(k, n_gold) + 1))
    return sum(1 / log2(i + 1) for i in ranks if i <= k) / ideal if ideal else 0.0


def metrics(ev, rows, gold):
    def cut(k):
        return [dict(row, retrieved_chunks=row["retrieved_chunks"][:k]) for row in rows]

    result = ev.compute_retrieval_metrics(cut(10))
    ranks = [relevant_ranks(row, gold) for row in rows]
    sizes = [len(gold[row["question_id"]]) for row in rows]
    result["candidate_recall"] = mean(len(r) / n for r, n in zip(ranks, sizes))
    for k in (5, 10):
        result[f"ndcg_at_{k}"] = mean(ndcg(r, n, k) for r, n in zip(ranks, sizes))
        result[f"evidence_at_{k}"] = ev.compute_evidence_metrics(cut(k))
    return result


def percentiles(samples):
    p = quantiles(samples, n=100, method="inclusive")
    return [p[49], p[94]]


def live_report(ev, rows, gold):
    timing = {key: percentiles([r[key] for r in rows])
              for key in ("retrieval_ms", "rerank_ms", "total_ms") if rows[0][key] is not None}
    orders = defaultdict(set)
    for r in rows:
        orders[r["question_id"]].add(tuple(ids(r)))
    return dict(metrics=metrics(ev, rows, gold), p50_p95_ms=timing,
                warm_order_counts={q: len(v) for q, v in orders.items()})


def restore(row, chunks):
    out = []
    for saved in row["retrieved_chunks"]:
        data = saved.copy()
        chunk = chunks[data["chunk_id"]]
        if data.pop("text_sha256") != digest(chunk.text) or chunk.paper_id != row["paper_id"]:
            raise ValueError("Saved candidate differs from indexed passage")
        out.append(RetrievedEvidence(text=chunk.text, **data))
    return out


def paired(ev, raw, depth, chunks, gold):
    cfg = raw["config"]
    rows = {name: [] for name in METHODS}
    counts = {}
    for index, (qid, pid, query) in enumerate(raw["cases"]):
        pools = {}
        for name in ("dense", "bm25"):
            saved = raw["methods"][name]["warm"][depth][index]
            if saved["question_id"] != qid or saved["paper_id"] != pid:
                raise ValueError("Unexpected case order")
            pools[name] = restore(saved, chunks)
        union = fuse_rrf(pid, pools["dense"], pools["bm25"], k=cfg["rrf_k"], top_k=2*int(depth))
        pools["rrf"] = union[:int(depth)]
        counts[qid] = dict(dense=len(pools["dense"]), bm25=len(pools["bm25"]),
                           unique_union=len(union), fused=len(pools["rrf"]))
        for name in ("dense", "rrf"):
            pool = pools[name]
            ranked = rerank(pid, query, pool, candidate_depth=int(depth),
                            top_k=int(depth), batch_size=cfg["batch_size"])
            if {h.source.chunk_id for h in ranked} != {h.chunk_id for h in pool}:
                raise ValueError("Reranker changed the pool")
            pools[name + "_ce"] = ranked
        for name, hits in pools.items():
            row = dict(question_id=qid, paper_id=pid, retrieved_chunks=[serialize(h) for h in hits])
            row["gold_ranks"] = relevant_ranks(row, gold)
            rows[name].append(row)
    return dict(counts=counts, rows=rows, metrics={
        name: metrics(ev, group, gold) for name, group in rows.items()
    })


def diagnostics(db, raw, ev, chunks, gold):
    report = {}
    for qid, pid, query in raw["cases"]:
        vector = embed_texts([query])[0]
        vectors = {m: run["query_vector_sha256"][qid] for m, run in raw["methods"].items()
                   if m != "bm25"}
        data = get_chroma_collection().get(where={"paper_id": pid}, include=["embeddings"])
        matrix = np.asarray(data["embeddings"])
        similarities = (matrix @ vector) / (np.linalg.norm(matrix, axis=1) * np.linalg.norm(vector))
        exact = [data["ids"][i] for i in np.argsort(-similarities)]
        info = dict(query_hashes_match=len(set(vectors.values()) | {digest(json.dumps(vector))}) == 1,
                    exact_cosine_ids=exact, comparisons={})
        for depth in raw["config"]["depths"]:
            orders = {}
            for name in ("dense", "dense_ce"):
                row = next(r for r in raw["methods"][name]["warm"][str(depth)]
                           if r["question_id"] == qid)
                orders[name] = [h["chunk_id"] for h in sorted(
                    row["retrieved_chunks"], key=lambda h: h.get("original_rank", 0))]
            a, b = orders.values()
            info["comparisons"][depth] = dict(same_order=a == b, shared=len(set(a) & set(b)),
                                               dense_exact_overlap=len(set(a) & set(exact[:depth])),
                                               second_exact_overlap=len(set(b) & set(exact[:depth])))
        if qid == "Q04":
            lexical = bm25_search(db, pid, query, top_k=len(exact))
            info["gold"] = []
            for entry in ev.evidence_map[qid]:
                chunk = chunks[entry["matched_chunk_id"]]
                anchor = entry["gold_evidence"]["text_anchor"]
                info["gold"].append(dict(
                    chunk_id=chunk.id, index=chunk.chunk_index, pages=[chunk.page_start, chunk.page_end],
                    section=chunk.section, anchor=anchor, present=anchor in " ".join(chunk.text.split()),
                    exact_rank=exact.index(chunk.id)+1, text_sha256=digest(chunk.text),
                    bm25_rank=next((i for i, h in enumerate(lexical, 1) if h.chunk_id == chunk.id), None)))
        report[qid] = info
    return report


def main():
    raw = json.loads(RAW.read_text(encoding="utf8"))
    cfg = raw["config"]
    if (cfg["model"], cfg["revision"]) != (MODEL, REVISION):
        raise ValueError("Model revision changed")
    from hashlib import sha256
    from pathlib import Path
    for path, expected in cfg["sha256"].items():
        if sha256(Path(path).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Input changed: {path}")
    ev = RetrievalEvaluator()
    gold = {qid: sorted({a["matched_chunk_id"] for a in ev.evidence_map[qid]
                         if a.get("matched_chunk_id")}) for qid, _, _ in raw["cases"]}
    report = dict(config=cfg, raw_sha256=sha256(RAW.read_bytes()).hexdigest(),
                  gold=gold, paired={}, live={})
    with SessionLocal() as db:
        chunks = {c.id: c for c in db.scalars(select(Chunk).where(
            Chunk.paper_id.in_({c[1] for c in raw["cases"]}), Chunk.vector_status == "indexed"))}
        for depth in map(str, cfg["depths"]):
            report["live"][depth] = {
                name: live_report(ev, run["warm"][depth], gold)
                for name, run in raw["methods"].items()}
            report["paired"][depth] = paired(ev, raw, depth, chunks, gold)
            print("paired depth", depth, flush=True)
        report["diagnostics"] = diagnostics(db, raw, ev, chunks, gold)
    (ROOT / "pilot_v1_reranking.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf8")


if __name__ == "__main__":
    main()

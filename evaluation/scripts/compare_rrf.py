"""Frozen pilot comparison. Each retriever starts in a fresh worker."""

from dataclasses import asdict
from hashlib import sha256
import json
from multiprocessing import get_context
from pathlib import Path
from statistics import quantiles
from time import perf_counter

from sqlalchemy import select

from backend.app.config import get_settings
from backend.app.db.models import Chunk
from backend.app.db.session import SessionLocal
from backend.app.retrieval.bm25 import B, K1, bm25_search
from backend.app.retrieval.hybrid import fuse_rrf, hybrid_search
from backend.app.retrieval.retriever import RetrievedEvidence, retrieve_evidence
from evaluation.scripts.evaluate_retrieval import (
    EVIDENCE_MAP_PATH, PILOT_PATH, RetrievalEvaluator,
)

ROOT = Path("evaluation/results")
HISTORY = ROOT / "retrieval_baseline_fixed_1797082168.json"
DIRECT = ROOT / "pilot_v1_dense_vs_bm25.json"
DEPTH = TOP = 10
K = 60
REPEATS = 10
METHODS = {"dense": retrieve_evidence, "bm25": bm25_search, "rrf": hybrid_search}


def measure(name, cases):
    search = METHODS[name]
    kwargs = {"candidate_depth": DEPTH, "k": K} if name == "rrf" else {}
    rows = {}
    samples = []
    with SessionLocal() as db:
        # First Q01 includes first DB checkout, lazy model and index loading.
        for index, (qid, pid, question) in enumerate([cases[0]] + cases * REPEATS):
            start = perf_counter()
            hits = search(db, pid, question, top_k=TOP, **kwargs)
            elapsed = (perf_counter() - start) * 1000
            if any(h.paper_id != pid for h in hits) or (name == "dense" and len(hits) != DEPTH):
                raise ValueError(f"Unexpected candidates for {name} {qid}")
            chunks = [asdict(h) for h in hits]
            for chunk in chunks:
                del chunk["text"]
            if index == 0:
                cold = elapsed
                continue
            if qid not in rows:
                rows[qid] = dict(question_id=qid, paper_id=pid, retrieved_chunks=chunks,
                                 warm_ms=[])
            if ids(rows[qid]) != [c["chunk_id"] for c in chunks]:
                raise ValueError(f"Unstable ranking for {name} {qid}")
            rows[qid]["warm_ms"].append(elapsed)
            samples.append(elapsed)
    p = quantiles(samples, n=100, method="inclusive")
    return dict(cold_q01_ms=cold, warm_p50_ms=p[49], warm_p95_ms=p[94], rows=rows)


def ids(row):
    return [c["chunk_id"] for c in row["retrieved_chunks"]]


def paired_fusion(report, ev):
    """Replay the same candidate IDs for quality despite cross-process ANN variation."""
    methods = report["methods"]
    hybrid = methods["rrf"]
    hybrid["timed_rows"] = hybrid.pop("rows")
    hybrid["timed_metrics"] = hybrid.pop("metrics")
    hybrid["rows"] = {}
    for qid, row in methods["dense"]["rows"].items():
        # Saved rankings omit passage text. Fusion uses only identity and ranks.
        sources = [
            [RetrievedEvidence(text="", **c)
             for c in methods[name]["rows"][qid]["retrieved_chunks"]]
            for name in ("dense", "bm25")
        ]
        hits = fuse_rrf(row["paper_id"], *sources, k=K, top_k=TOP)
        chunks = [asdict(h) for h in hits]
        for chunk in chunks:
            del chunk["text"]
        hybrid["rows"][qid] = dict(question_id=qid, paper_id=row["paper_id"],
                                   retrieved_chunks=chunks)
    rows = list(hybrid["rows"].values())
    hybrid["metrics"] = {**ev.compute_retrieval_metrics(rows),
                         **ev.compute_evidence_metrics(rows)}
    print("paired RRF", hybrid["metrics"])


def main():
    ev = RetrievalEvaluator()
    cases = [(q["question_id"], ev.paper_key_to_id[q["paper_scope"][0]], q["question"])
             for q in ev.pilot_data["questions"] if ev.is_evaluable_for_retrieval(q)]
    history = json.loads(HISTORY.read_text(encoding="utf8"))
    if history["evidence_mapping"] != ev.evidence_map or [c[0] for c in cases] != [
        f"Q0{i}" for i in range(1, 7)
    ]:
        raise ValueError("Frozen cohort or mapping changed")
    gold = {qid: {a["matched_chunk_id"] for a in ev.evidence_map[qid]
                  if a.get("matched_chunk_id")} for qid, _, _ in cases}
    with SessionLocal() as db:
        for qid, pid, _ in cases:
            indexed = set(db.scalars(select(Chunk.id).where(
                Chunk.paper_id == pid, Chunk.vector_status == "indexed")))
            if not gold[qid] <= indexed:
                raise ValueError(f"Stale mapping for {qid}")

    config = dict(candidate_depth=DEPTH, top_k=TOP, rrf_k=K, repeats=REPEATS,
                  model=get_settings().embedding_model, bm25_k1=K1, bm25_b=B,
                  latency="fresh process Q01 then repeated Q01-Q06, inclusive percentiles",
                  sha256={Path(p).name: sha256(Path(p).read_bytes()).hexdigest()
                          for p in (PILOT_PATH, EVIDENCE_MAP_PATH, HISTORY, DIRECT)})
    report = dict(config=config, questions={}, methods={})
    with get_context("spawn").Pool(1, maxtasksperchild=1) as pool:
        for name in METHODS:
            result = pool.apply(measure, (name, cases))
            rows = list(result["rows"].values())
            result["metrics"] = {**ev.compute_retrieval_metrics(rows),
                                 **ev.compute_evidence_metrics(rows)}
            report["methods"][name] = result
            print(name, {k: v for k, v in result.items() if k != "rows"}, flush=True)

    finish_report(report, ev, history, gold)


def finish_report(report, ev, history, gold):
    paired_fusion(report, ev)
    direct = json.loads(DIRECT.read_text(encoding="utf8"))["dense"]["results"]
    old = {r["question_id"]: r for r in history["retrieval_results"]
           if r["question_id"] in gold}
    before = {r["question_id"]: r for r in direct}
    if old.keys() != gold.keys() or before.keys() != gold.keys():
        raise ValueError("Historical cohort mismatch")
    report["replay"] = dict(http=ev.compute_retrieval_metrics(list(old.values())),
                            direct=ev.compute_retrieval_metrics(direct),
                            mappings_identical=True, http_config=history["config"])
    if report["replay"]["http"]["recall_at_5"] != history["metrics"]["recall_at_5"]:
        raise ValueError("Historical Recall@5 mismatch")
    for qid in gold:
        rows = {n: r["rows"][qid] for n, r in report["methods"].items()}
        ranks = {n: [i for i, cid in enumerate(ids(row), 1) if cid in gold[qid]]
                 for n, row in {**rows, "http": old[qid], "phase31": before[qid]}.items()}
        unique = {}
        for depth in (1, 3, 5, 10):
            d, b = (set(ids(rows[n])[:depth]) & gold[qid] for n in ("dense", "bm25"))
            unique[depth] = dict(dense_only=sorted(d-b), bm25_only=sorted(b-d),
                                 shared=sorted(d & b))
        report["questions"][qid] = dict(
            gold=sorted(gold[qid]), relevant_ranks=ranks, contributions=unique,
            http_error=old[qid]["error"], http_ids=ids(old[qid]),
            phase31_ids=ids(before[qid]), same_ids=ids(old[qid]) == ids(before[qid]),
            per_method={n: ev.compute_retrieval_metrics([r]) for n, r in rows.items()})
        print(qid, ranks, unique[10])
    (ROOT / "pilot_v1_rrf.json").write_text(json.dumps(report, indent=2) + "\n",
                                              encoding="utf8")


if __name__ == "__main__":
    main()

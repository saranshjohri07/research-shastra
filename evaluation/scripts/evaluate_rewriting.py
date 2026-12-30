"""Prepared conversations only. No generation, persisted messages or answer prompts."""

from dataclasses import asdict
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
from statistics import mean
from time import perf_counter

from huggingface_hub import try_to_load_from_cache
from pypdf import PdfReader
from sqlalchemy import select

from backend.app.config import get_settings
from backend.app.db.models import Paper, Chunk
from backend.app.db.session import SessionLocal
from backend.app.retrieval.bm25 import B, K1
from backend.app.retrieval.hybrid import hybrid_search
from backend.app.retrieval.query_rewriting import (
    MAX_MESSAGES, MAX_TITLE, MAX_TOPIC, PaperContext, Turn, rewrite_query,
)
from backend.app.retrieval.retriever import retrieve_evidence
from evaluation.scripts.analyze_reranking import metrics, percentiles, relevant_ranks
from evaluation.scripts.benchmark_reranking import serialize
from evaluation.scripts.evaluate_retrieval import RetrievalEvaluator, PILOT_PATH, EVIDENCE_MAP_PATH

DATA = Path("evaluation/datasets/conversation_rewriting_v1.json")
OUTPUT = Path("evaluation/results/conversation_rewriting_v1.json")
REPEATS = 3
DEPTH = 10
K = 60


def fingerprint(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def verify_anchors(db, ev, cases, contexts):
    pages, chunks, mapping = {}, {}, {}
    for paper in ev.pilot_data["corpus"]:
        key = paper["paper_key"]
        pdf = Path("evaluation/corpus") / paper["filename"]
        if fingerprint(pdf) != paper["sha256"]:
            raise ValueError(f"Unexpected PDF for {key}")
        pages[key] = PdfReader(pdf).pages
        chunks[key] = db.scalars(select(Chunk).where(
            Chunk.paper_id == contexts[key].paper_id, Chunk.vector_status == "indexed"
        ).order_by(Chunk.chunk_index, Chunk.id)).all()
    for case in cases:
        entries = []
        for anchor in case["anchors"]:
            key, = case["scope"]
            page, text = anchor["page"], anchor["text"]
            if text not in " ".join(pages[key][page-1].extract_text().split()):
                raise ValueError(f"Missing PDF anchor {case['id']}")
            matches = [c.id for c in chunks[key] if c.page_start <= page <= c.page_end
                       and text in " ".join(c.text.split())]
            if not matches:
                raise ValueError(f"Missing indexed anchor {case['id']}")
            entries.append(dict(**anchor, matched_chunk_id=matches[0], matches=matches))
        mapping[case["id"]] = entries
    return mapping


def prepare(case, contexts):
    papers = [contexts[k] for k in case["scope"]]
    turns = [Turn(t["role"], t["content"], tuple(contexts[k].paper_id for k in t["scope"]))
             for t in case["history"]]
    start = perf_counter()
    plan = rewrite_query(case["question"], papers, turns)
    return plan, (perf_counter()-start)*1000


def check(case, plan, contexts):
    expected = case["expected"]
    q = case["question"]
    hint = expected["context"]
    clarify = expected["behavior"] == "clarify"
    scope_ok = tuple(contexts[k].paper_id for k in expected["paper_scope"]) == plan.paper_ids
    query = plan.retrieval_query
    if not scope_ok or plan.original != q:
        raise ValueError("Question or scope changed")
    return dict(clarification_correct=(query is None) == clarify,
                context_correct=(hint.casefold() in (query or "").casefold()) if hint else None,
                unnecessary=(query is not None and query != q) if not hint and not clarify else None,
                intent_proxy=(query is not None and query.endswith(q)
                              and (not hint or hint.casefold() in query.casefold())) if not clarify else None)


def retrieve(db, name, pid, query, depth):
    if name == "dense":
        return retrieve_evidence(db, pid, query, top_k=depth)
    return hybrid_search(db, pid, query, top_k=depth, candidate_depth=depth, k=K)


def timed_run(db, name, case, contexts, rewritten, depth=DEPTH):
    start = perf_counter()
    if rewritten:
        plan, cost = prepare(case, contexts)
        pid, = plan.paper_ids
        query = plan.retrieval_query
    else:
        pid = contexts[case["scope"][0]].paper_id
        query, cost = case["question"], 0.0
    search_start = perf_counter()
    hits = retrieve(db, name, pid, query, depth) if query else []
    end = perf_counter()
    if any(h.paper_id != pid for h in hits):
        raise ValueError("Paper scope violation")
    return dict(question_id=case["id"], paper_id=pid, query=query,
                rewrite_ms=cost, retrieval_ms=(end-search_start)*1000,
                total_ms=(end-start)*1000, retrieved_chunks=[serialize(h) for h in hits])


def summarize(report, ev, gold, cases):
    for group in ("standalone", "follow_up", "all"):
        chosen = [c["id"] for c in cases if group in ("all", c["kind"])]
        checks = [report["plans"][qid]["checks"] for qid in chosen]
        summary = {}
        for key in checks[0]:
            values = [v[key] for v in checks if v[key] is not None]
            summary[key] = dict(count=sum(values), denominator=len(values),
                                rate=mean(values) if values else None)
        summary["retrieval"] = {}
        for mode, samples in report["runs"].items():
            rows = [s for s in samples if s["question_id"] in chosen]
            first = list({r["question_id"]: r for r in reversed(rows)}.values())
            if any(len({tuple(h["chunk_id"] for h in r["retrieved_chunks"])
                        for r in rows if r["question_id"] == q}) > 1 for q in chosen):
                raise ValueError(f"Unstable warm ranking in {mode}")
            summary["retrieval"][mode] = dict(
                metrics=metrics(ev, first, gold),
                p50_p95={k: percentiles([s[k] for s in rows])
                         for k in ("rewrite_ms", "retrieval_ms", "total_ms")},
                gold_ranks={r["question_id"]: relevant_ranks(r, gold) for r in first})
        report["summary"][group] = summary


def add_query_diagnostics(report):
    """Count local encoder input tokens and compare ranks outside the timed path."""
    from transformers import AutoTokenizer

    cfg = report["config"]
    tokenizer = AutoTokenizer.from_pretrained(
        cfg["model"], revision=cfg["revision"], local_files_only=True
    )
    for mode, rows in report["runs"].items():
        for row in rows:
            query = row["query"]
            row["embedding_tokens"] = len(tokenizer.encode(
                query, truncation=True, max_length=512
            )) if query else 0
    for summary in report["summary"].values():
        summary["changes"] = {}
        for mode, result in summary["retrieval"].items():
            counts = [row["embedding_tokens"] for row in report["runs"][mode]
                      if row["question_id"] in result["gold_ranks"]]
            result["mean_embedding_tokens"] = mean(counts)
        for method in ("dense", "hybrid"):
            before = summary["retrieval"][method + "_raw"]["gold_ranks"]
            after = summary["retrieval"][method + "_rewritten"]["gold_ranks"]
            changes = {"improved": [], "regressed": [], "unchanged": []}
            for qid in before:
                old = min(before[qid], default=DEPTH+1)
                new = min(after[qid], default=DEPTH+1)
                key = "improved" if new < old else "regressed" if new > old else "unchanged"
                changes[key].append(qid)
            summary["changes"][method] = changes


def main():
    ev = RetrievalEvaluator()
    data = json.loads(DATA.read_text(encoding="utf8"))
    cases = data["cases"]
    model = get_settings().embedding_model
    cached = try_to_load_from_cache(model, "config.json")
    modes = ["dense_raw", "dense_rewritten", "hybrid_raw", "hybrid_rewritten"]
    report = dict(dataset=data, config=dict(
        hashes={str(p): fingerprint(p) for p in (DATA, PILOT_PATH, EVIDENCE_MAP_PATH,
                                                Path("backend/app/retrieval/query_rewriting.py"))},
        model=model, revision=Path(cached).parent.name if isinstance(cached, str) else None,
        versions={p: version(p) for p in ("sentence-transformers", "torch", "chromadb", "pypdf")},
        depth=DEPTH, repeats=REPEATS, k=K, k1=K1, b=B, max_messages=MAX_MESSAGES,
        max_title=MAX_TITLE, max_topic=MAX_TOPIC, rewrite="deterministic",
        extra_llm_calls=0, llm_tokens=0, llm_cost_usd=0),
        plans={}, runs={m: [] for m in modes}, summary={})
    with SessionLocal() as db:
        contexts = {}
        for key, pid in ev.paper_key_to_id.items():
            p = db.get(Paper, pid)
            contexts[key] = PaperContext(pid, p.title, Path(p.filename).name)
        report["papers"] = {key: asdict(p) for key, p in contexts.items()}
        for case in cases:
            plan, elapsed = prepare(case, contexts)
            report["plans"][case["id"]] = dict(**asdict(plan), rewrite_ms=elapsed,
                                                checks=check(case, plan, contexts))
        mapping = verify_anchors(db, ev, cases, contexts)
        report["anchors"] = mapping
        gold = {qid: {a["matched_chunk_id"] for a in entries} for qid, entries in mapping.items()}
        eligible = [c for c in cases if c["expected"]["behavior"] == "answerable"]
        if any(not gold[c["id"]] or len(c["scope"]) != 1 for c in eligible):
            raise ValueError("Missing single-paper gold")
        q04 = next(c for c in eligible if c["question"] == next(
            q["question"] for q in ev.pilot_data["questions"] if q["question_id"] == "Q04"))
        if gold[q04["id"]] != {a["matched_chunk_id"] for a in ev.evidence_map["Q04"]}:
            raise ValueError("Q04 mapping differs from pilot")
        ev.evidence_map = mapping  # Local evaluator only. Never persist over pilot mappings.
        for name in ("dense", "hybrid"):
            timed_run(db, name, eligible[0], contexts, False)
        for i in range(REPEATS):
            for j, case in enumerate(eligible):
                offset = (i+j) % len(modes)
                for mode in modes[offset:] + modes[:offset]:
                    name, variant = mode.split("_")
                    report["runs"][mode].append(timed_run(
                        db, name, case, contexts, variant == "rewritten"))
            print("Warm pass", i+1, flush=True)
        report["q04_depth_probe"] = {}
        for depth in (20, 30):
            report["q04_depth_probe"][depth] = {}
            for mode in modes:
                name, variant = mode.split("_")
                row = timed_run(db, name, q04, contexts, variant == "rewritten", depth)
                row["gold_ranks"] = relevant_ranks(row, gold)
                report["q04_depth_probe"][depth][mode] = row
        summarize(report, ev, gold, cases)
    add_query_diagnostics(report)
    OUTPUT.write_text(json.dumps(report, indent=2)+"\n", encoding="utf8")
    print(OUTPUT)


if __name__ == "__main__":
    main()

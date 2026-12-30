"""Phase 3 selection. Keep cohorts separate and run each mode in a fresh worker."""

from argparse import ArgumentParser
from dataclasses import asdict, replace
from importlib.metadata import version
import json
from multiprocessing import get_context
from pathlib import Path
import re
from time import perf_counter

from huggingface_hub import try_to_load_from_cache
from sqlalchemy import select

from backend.app.config import get_settings
from backend.app.db.models import Chunk, Paper
from backend.app.db.session import SessionLocal
from backend.app.retrieval.bm25 import B, K1
from backend.app.retrieval.pipeline import RetrievalConfig, retrieve
from backend.app.retrieval.query_rewriting import PaperContext, Turn
from backend.app.retrieval.reranker import MODEL, REVISION
from evaluation.scripts.analyze_reranking import metrics, percentiles, relevant_ranks
from evaluation.scripts.benchmark_reranking import ROOT, serialize
from evaluation.scripts.evaluate_retrieval import RetrievalEvaluator, PILOT_PATH, EVIDENCE_MAP_PATH
from evaluation.scripts.evaluate_rewriting import (
    DATA, OUTPUT, REPEATS, check, fingerprint, prepare, verify_anchors,
)

DEPTHS = (20, 10, 30)
MODES = {
    "dense": RetrievalConfig(),
    "bm25": RetrievalConfig(method="bm25"),
    "hybrid": RetrievalConfig(method="hybrid"),
    "dense_rw": RetrievalConfig(rewrite=True),
    "hybrid_rw": RetrievalConfig(method="hybrid", rewrite=True),
    "hybrid_rw_ce": RetrievalConfig(method="hybrid", rewrite=True, cross_encoder=True),
}


def measure(name, cases):
    """Retain all candidates for scoring. Serialize outside the timed region."""
    method = MODES[name]
    runs = {}
    with SessionLocal() as db:
        for depth in DEPTHS:
            cfg = replace(method, candidate_depth=depth, top_k=depth)
            rows = {}
            for i, (qid, paper, question, turns) in enumerate([cases[0]] + cases * REPEATS):
                start = perf_counter()
                result = retrieve(db, paper, question, history=turns, config=cfg)
                ms = (perf_counter()-start)*1000
                ids = [getattr(h, "source", h).chunk_id for h in result.hits]
                if len(set(ids)) != result.candidate_count:
                    raise ValueError(f"Duplicate or dropped candidate: {qid}")
                if i == 0:
                    if depth == DEPTHS[0]:
                        cold = dict(question_id=qid, depth=depth, ms=ms, ids=ids)
                    continue
                if qid not in rows:
                    rows[qid] = dict(question_id=qid, plan=asdict(result.plan),
                                     score_type=result.score_type, warm_ms=[],
                                     retrieved_chunks=[serialize(h) for h in result.hits])
                row = rows[qid]
                if ids != [h["chunk_id"] for h in row["retrieved_chunks"]]:
                    raise ValueError(f"Unstable warm ranking: {qid}")
                row["warm_ms"].append(ms)
            runs[depth] = list(rows.values())
    return cold, runs


def section_preference(question):
    """Evaluation-only broad intent heuristic. Never use gold or dataset IDs."""
    q = question.casefold()
    if re.search(r"\b(overview|summari[sz]e|paper about|study about|abstract)\b", q):
        return ("abstract", "introduction")
    if re.search(r"\b(methodology|methods?|approach|experimental setup)\b", q):
        return ("method", "approach", "experimental")
    if re.search(r"\b(main findings|key findings|results?|conclusions?)\b", q):
        return ("conclusion", "result")
    return ()


def normalized_section(hit):
    return re.sub("[^a-z]", "", (hit["section"] or "").casefold())


def prefer_sections(row):
    priorities = section_preference(row["plan"]["original"])

    def priority(hit):
        label = normalized_section(hit)
        return next((i for i, p in enumerate(priorities) if label.startswith(p)), len(priorities))

    return dict(row, retrieved_chunks=sorted(row["retrieved_chunks"], key=priority))


def section_leads(row, inventory):
    """Second offline probe. Prepend one opening passage per matching section family."""
    leads = []
    for prefix in section_preference(row["plan"]["original"]):
        match = next((h for h in inventory if normalized_section(h).startswith(prefix)), None)
        if match:
            leads.append(match)
    pool = row["retrieved_chunks"]
    seen = {h["chunk_id"] for h in leads}
    ranked = leads + [h for h in pool if h["chunk_id"] not in seen]
    return dict(row, retrieved_chunks=ranked[:len(pool)])


def score(ev, gold, rows):
    return dict(metrics=metrics(ev, rows, gold),
                ranks={r["question_id"]: relevant_ranks(r, gold) for r in rows},
                counts=[len(r["retrieved_chunks"]) for r in rows])


def evaluate(pool, dataset, cases, ev, mapping, controls):
    gold = {qid: {a["matched_chunk_id"] for a in mapping[qid] if a.get("matched_chunk_id")}
            for qid, *_ in cases}
    if not all(gold.values()):
        raise ValueError("Unmapped case")
    ev.evidence_map = mapping
    model = get_settings().embedding_model
    cached = try_to_load_from_cache(model, "config.json")
    report = dict(dataset=dataset, controls=controls, papers={p.paper_id: asdict(p) for _, p, *_ in cases},
                  gold={q: sorted(v) for q, v in gold.items()}, methods={},
                  config=dict(repeats=REPEATS, depths=DEPTHS, model=model,
                              revision=Path(cached).parent.name, ce=MODEL, ce_revision=REVISION,
                              b=B, k1=K1, versions={p: version(p) for p in (
                                  "sentence-transformers", "torch", "chromadb", "transformers")},
                              hashes={str(p): fingerprint(p) for p in
                                      (PILOT_PATH, EVIDENCE_MAP_PATH, DATA, OUTPUT)}))
    for name, cfg in MODES.items():
        cold, runs = pool.apply(measure, (name, cases))
        entry = dict(cold=cold, config=asdict(cfg), depths={})
        for depth, rows in runs.items():
            result = score(ev, gold, rows)
            result["config"] = dict(asdict(cfg), candidate_depth=depth, top_k=depth)
            result["p50_p95_ms"] = percentiles([t for r in rows for t in r["warm_ms"]])
            result["rows"] = rows
            if name == "hybrid_rw":
                preferred = [prefer_sections(r) for r in rows]
                section = score(ev, gold, preferred)
                section["orders"] = {r["question_id"]: [c["chunk_id"] for c in r["retrieved_chunks"]]
                                     for r in preferred}
                result["section_probe"] = section
            entry["depths"][depth] = result
        report["methods"][name] = entry
        print(dataset, name, round(cold["ms"]), flush=True)
        path = ROOT / f"{dataset}_selection.json"
        path.write_text(json.dumps(report, separators=(",", ":")) + "\n", encoding="utf8")


def main():
    ev = RetrievalEvaluator()
    pilot_map = ev.evidence_map
    pilot = [c for c in ev.pilot_data["questions"] if ev.is_evaluable_for_retrieval(c)]
    chats = json.loads(DATA.read_text(encoding="utf8"))["cases"]
    previous = json.loads(OUTPUT.read_text(encoding="utf8"))
    with SessionLocal() as db:
        contexts = {}
        for key, pid in ev.paper_key_to_id.items():
            p = db.get(Paper, pid)
            contexts[key] = PaperContext(pid, p.title, Path(p.filename).name)
        mapping = verify_anchors(db, ev, chats, contexts)
        if mapping != previous["anchors"]:
            raise ValueError("Frozen conversation mapping changed")
    controls = {c["id"]: check(c, prepare(c, contexts)[0], contexts) for c in chats}
    chat_cases = [(c["id"], contexts[c["scope"][0]], c["question"], [
        Turn(t["role"], t["content"], tuple(contexts[k].paper_id for k in t["scope"]))
        for t in c["history"]]) for c in chats if c["expected"]["behavior"] == "answerable"]
    pilot_cases = [(q["question_id"], contexts[q["paper_scope"][0]], q["question"], [])
                   for q in pilot]
    if len(pilot_cases) != 6 or len(chat_cases) != 16:
        raise ValueError("Unexpected cohort")
    with get_context("spawn").Pool(1, maxtasksperchild=1) as pool:
        evaluate(pool, "pilot_v1", pilot_cases, ev, pilot_map, {})
        evaluate(pool, "conversation_rewriting_v1", chat_cases, ev, mapping, controls)


def analyze_saved():
    """Check saved trials and add the offline paper-wide section probe."""
    ev = RetrievalEvaluator()
    for dataset in ("pilot_v1", "conversation_rewriting_v1"):
        path = ROOT / f"{dataset}_selection.json"
        report = json.loads(path.read_text(encoding="utf8"))
        if set(report["methods"]) != set(MODES):
            raise ValueError("Incomplete benchmark")
        for name, expected in report["config"]["hashes"].items():
            if fingerprint(name) != expected:
                raise ValueError(f"Changed input {name}")
        gold = {qid: set(values) for qid, values in report["gold"].items()}
        ev.evidence_map = {qid: [dict(matched_chunk_id=cid) for cid in values]
                           for qid, values in gold.items()}
        sections = {}
        with SessionLocal() as db:
            for pid in report["papers"]:
                rows = db.scalars(select(Chunk).where(
                    Chunk.paper_id == pid, Chunk.vector_status == "indexed"
                ).order_by(Chunk.chunk_index, Chunk.id))
                sections[pid] = [dict(chunk_id=c.id, section=c.section, index=c.chunk_index)
                                 for c in rows]
        report["sections"] = sections
        for method, run in report["methods"].items():
            for key, result in run["depths"].items():
                rows = result["rows"]
                if set(r["question_id"] for r in rows) != set(gold):
                    raise ValueError("Different cohorts")
                for row in rows:
                    pid, = row["plan"]["paper_ids"]
                    allowed = {c["chunk_id"] for c in sections[pid]}
                    hits = row["retrieved_chunks"]
                    # A lexical pool can have fewer positive matches than requested.
                    if (len(row["warm_ms"]) != REPEATS or len(hits) > int(key)
                            or len({h["chunk_id"] for h in hits}) != len(hits)
                            or not gold[row["question_id"]] <= allowed
                            or any(h["paper_id"] != pid or h["chunk_id"] not in allowed
                                   for h in hits)):
                        raise ValueError("Invalid scope, depth or timing count")
                if score(ev, gold, rows)["metrics"] != result["metrics"]:
                    raise ValueError("Metric replay mismatch")
                if method == "hybrid_rw":
                    probe = [section_leads(r, sections[r["plan"]["paper_ids"][0]]) for r in rows]
                    stats = score(ev, gold, probe)
                    stats["orders"] = {r["question_id"]: [h["chunk_id"] for h in r["retrieved_chunks"]]
                                       for r in probe}
                    result["section_leads"] = stats
        path.write_text(json.dumps(report, separators=(",", ":")) + "\n", encoding="utf8")
        print(dataset, "verified")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--analyze-only", action="store_true", help="Reuse saved trials")
    if not parser.parse_args().analyze_only:
        main()
    analyze_saved()

#!/usr/bin/env python
"""
ResearchShastra Retrieval-Only Baseline Evaluation - Fixed Version
Correct denominators: only single-paper answerable questions with gold evidence (Q01-Q06).
"""

import json
import time
import requests
import os
from dataclasses import asdict
from typing import List, Dict, Any
from backend.app.db.session import engine
from sqlalchemy import text

API_BASE = "http://127.0.0.1:8000"
PILOT_PATH = "evaluation/datasets/pilot_v1.json"
EVIDENCE_MAP_PATH = "evaluation/results/gold_evidence_mapping.json"
RESULTS_DIR = "evaluation/results"

class RetrievalEvaluator:
    def __init__(self):
        self.session = requests.Session()
        self.session.timeout = 120
        self.pilot_data = self.load_pilot()
        self.evidence_map = self.load_evidence_map()
        self.paper_key_to_id = self.build_paper_mapping()
        self.results = {
            'retrieval': [],
            'metrics': None,
            'config': self.get_config_fingerprint(),
        }
    
    def load_pilot(self):
        with open(PILOT_PATH, 'r') as f:
            return json.load(f)
    
    def load_evidence_map(self):
        with open(EVIDENCE_MAP_PATH, 'r') as f:
            return json.load(f)
    
    def build_paper_mapping(self):
        mapping = {}
        with engine.connect() as conn:
            result = conn.execute(text("SELECT id, filename FROM papers WHERE index_status = 'indexed'"))
            db_papers = {str(r[0]): r[1] for r in result}
            
            for paper in self.pilot_data['corpus']:
                target_fn = paper['filename']
                for pid, fn in db_papers.items():
                    if fn.endswith(target_fn) or fn == target_fn:
                        mapping[paper['paper_key']] = pid
                        break
        return mapping
    
    def get_config_fingerprint(self):
        return {
            'embedding_model': 'BAAI/bge-base-en-v1.5',
            'embedding_dim': 768,
            'chunking_max_chars': 1500,
            'chunking_overlap': 200,
            'retrieval_top_k': 5,
            'similarity_threshold': 0.25,
            'git_revision': '6a12feb',
        }
    
    def is_evaluable_for_retrieval(self, q: Dict) -> bool:
        """Check if question should be evaluated for retrieval metrics.
        Only single-paper answerable questions with gold evidence."""
        if q['requires_multi_paper']:
            return False
        if q['expected_answerability'] != 'answerable':
            return False
        qid = q['question_id']
        if qid not in self.evidence_map:
            return False
        # Check if there's actual gold evidence
        has_gold = any(ge.get('matched_chunk_id') for ge in self.evidence_map.get(qid, []))
        return has_gold
    
    def retrieve(self, paper_id: str, question: str, top_k: int = 10) -> Dict:
        """Retrieve chunks for a single paper."""
        start = time.perf_counter()
        try:
            resp = self.session.post(
                f"{API_BASE}/research/query",
                json={'paper_id': paper_id, 'question': question, 'top_k': top_k},
                timeout=30
            )
            latency = (time.perf_counter() - start) * 1000
            if resp.status_code == 200:
                result = resp.json()
                evidence = result.get('evidence', [])
                chunks = []
                for e in evidence:
                    chunks.append({
                        'evidence_id': e['evidence_id'],
                        'chunk_id': e['chunk_id'],
                        'paper_id': e['paper_id'],
                        'similarity': e['similarity'],
                        'page_start': e['page_start'],
                        'page_end': e['page_end'],
                        'section': e['section'],
                    })
                return {
                    'retrieved_chunks': chunks,
                    'retrieval_latency_ms': latency,
                    'error': None
                }
            else:
                return {
                    'retrieved_chunks': [],
                    'retrieval_latency_ms': latency,
                    'error': f"HTTP {resp.status_code}"
                }
        except Exception as e:
            latency = (time.perf_counter() - start) * 1000
            return {
                'retrieved_chunks': [],
                'retrieval_latency_ms': latency,
                'error': str(e)
            }
    
    def retrieve_multi(self, paper_ids: List[str], question: str, top_k: int = 10) -> Dict:
        """Retrieve from first paper (Simple RAG limitation)."""
        return self.retrieve(paper_ids[0], question, top_k)
    
    def compute_retrieval_metrics(self, results: List[Dict]) -> Dict[str, float]:
        """Compute Recall@K, Precision@K, MRR."""
        ks = [1, 3, 5, 10]
        recall = {f'recall_at_{k}': 0.0 for k in ks}
        precision = {f'precision_at_{k}': 0.0 for k in ks}
        mrr = 0.0
        count = 0
        
        for r in results:
            qid = r['question_id']
            if qid not in self.evidence_map:
                continue
            
            gold_chunk_ids = set()
            for ge in self.evidence_map[qid]:
                if ge.get('matched_chunk_id'):
                    gold_chunk_ids.add(ge['matched_chunk_id'])
            
            if not gold_chunk_ids:
                continue
            
            retrieved_ids = [c['chunk_id'] for c in r['retrieved_chunks']]
            
            for k in ks:
                hits = len(set(retrieved_ids[:k]) & gold_chunk_ids)
                recall[f'recall_at_{k}'] += hits / len(gold_chunk_ids)
            
            for k in ks:
                hits = len(set(retrieved_ids[:k]) & gold_chunk_ids)
                precision[f'precision_at_{k}'] += hits / k if k > 0 else 0
            
            for rank, cid in enumerate(retrieved_ids, 1):
                if cid in gold_chunk_ids:
                    mrr += 1.0 / rank
                    break
            
            count += 1
        
        if count > 0:
            for k in ks:
                recall[f'recall_at_{k}'] /= count
                precision[f'precision_at_{k}'] /= count
            mrr /= count
        
        return {**recall, **precision, 'mrr': mrr, 'evaluated_questions': count}
    
    def compute_evidence_metrics(self, results: List[Dict]) -> Dict[str, float]:
        """Compute Evidence Precision, Recall, F1."""
        total_precision = 0.0
        total_recall = 0.0
        count = 0
        
        for r in results:
            qid = r['question_id']
            if qid not in self.evidence_map:
                continue
            
            gold_chunk_ids = set()
            for ge in self.evidence_map[qid]:
                if ge.get('matched_chunk_id'):
                    gold_chunk_ids.add(ge['matched_chunk_id'])
            
            if not gold_chunk_ids:
                continue
            
            retrieved_ids = set(c['chunk_id'] for c in r['retrieved_chunks'])
            
            tp = len(retrieved_ids & gold_chunk_ids)
            fp = len(retrieved_ids - gold_chunk_ids)
            fn = len(gold_chunk_ids - retrieved_ids)
            
            prec = tp / (tp + fp) if (tp + fp) > 0 else 0
            rec = tp / (tp + fn) if (tp + fn) > 0 else 0
            
            total_precision += prec
            total_recall += rec
            count += 1
        
        if count > 0:
            avg_prec = total_precision / count
            avg_rec = total_recall / count
            f1 = 2 * avg_prec * avg_rec / (avg_prec + avg_rec) if (avg_prec + avg_rec) > 0 else 0
        else:
            avg_prec = avg_rec = f1 = 0
        
        return {
            'evidence_precision': avg_prec,
            'evidence_recall': avg_rec,
            'evidence_f1': f1,
            'evaluated_questions': count
        }
    
    def run(self):
        print("Starting retrieval-only baseline evaluation (fixed denominators)...")
        print(f"Dataset: {self.pilot_data['dataset_id']}")
        print(f"Questions: {len(self.pilot_data['questions'])}")
        print(f"Paper mapping: {self.paper_key_to_id}")
        
        retrieval_results = []
        
        for i, q in enumerate(self.pilot_data['questions']):
            qid = q['question_id']
            paper_ids = [self.paper_key_to_id[pk] for pk in q['paper_scope']]
            
            print(f"[{i+1}/{len(self.pilot_data['questions'])}] {qid}: {q['question'][:60]}...")
            print(f"  Scope: {q['paper_scope']} -> {paper_ids}")
            print(f"  Expected: {q['expected_answerability']}, multi-paper: {q['requires_multi_paper']}")
            
            # Check if evaluable for retrieval metrics
            evaluable = self.is_evaluable_for_retrieval(q)
            if not evaluable:
                reason = []
                if q['requires_multi_paper']:
                    reason.append("multi-paper")
                if q['expected_answerability'] != 'answerable':
                    reason.append("unanswerable")
                if qid not in self.evidence_map or not any(ge.get('matched_chunk_id') for ge in self.evidence_map.get(qid, [])):
                    reason.append("no gold evidence")
                print(f"  SKIPPED for retrieval metrics: {', '.join(reason)}")
                # Still run retrieval for record-keeping but don't include in metrics
                ret = self.retrieve_multi(paper_ids, q['question'], top_k=10)
                ret['question_id'] = qid
                ret['evaluable'] = False
                retrieval_results.append(ret)
                print(f"  Retrieved: {len(ret['retrieved_chunks'])} chunks in {ret['retrieval_latency_ms']:.1f}ms")
                continue
            
            # Run retrieval at K=10 for metrics
            ret = self.retrieve_multi(paper_ids, q['question'], top_k=10)
            ret['question_id'] = qid
            ret['evaluable'] = True
            retrieval_results.append(ret)
            
            print(f"  Retrieved: {len(ret['retrieved_chunks'])} chunks in {ret['retrieval_latency_ms']:.1f}ms")
            if ret['error']:
                print(f"  ERROR: {ret['error']}")
        
        # Filter evaluable results for metrics
        evaluable_results = [r for r in retrieval_results if r.get('evaluable', False)]
        
        # Compute metrics
        print("\n=== Computing Metrics ===")
        
        retrieval_metrics = self.compute_retrieval_metrics(evaluable_results)
        evidence_metrics = self.compute_evidence_metrics(evaluable_results)
        
        all_metrics = {**retrieval_metrics, **evidence_metrics}
        
        # Save results
        os.makedirs(RESULTS_DIR, exist_ok=True)
        
        output = {
            'dataset': self.pilot_data['dataset_id'],
            'config': self.get_config_fingerprint(),
            'retrieval_results': retrieval_results,
            'metrics': all_metrics,
            'evidence_mapping': self.evidence_map,
            'unsupported_questions': [q['question_id'] for q in self.pilot_data['questions'] if q['requires_multi_paper']],
            'evaluable_questions': [q['question_id'] for q in self.pilot_data['questions'] if self.is_evaluable_for_retrieval(q)],
            'timestamp': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        }
        
        output_path = os.path.join(RESULTS_DIR, f'retrieval_baseline_fixed_{int(time.time())}.json')
        with open(output_path, 'w') as f:
            json.dump(output, f, indent=2, default=str)
        
        print(f"\n=== RESULTS ===")
        print(f"Results saved to: {output_path}")
        print("\nRetrieval Metrics (6 single-paper answerable questions):")
        for k in ['recall_at_1', 'recall_at_3', 'recall_at_5', 'recall_at_10', 'mrr']:
            print(f"  {k}: {retrieval_metrics.get(k, 0):.4f}")
        print(f"  precision_at_1: {retrieval_metrics.get('precision_at_1', 0):.4f}")
        print(f"  precision_at_3: {retrieval_metrics.get('precision_at_3', 0):.4f}")
        print(f"  precision_at_5: {retrieval_metrics.get('precision_at_5', 0):.4f}")
        print(f"  precision_at_10: {retrieval_metrics.get('precision_at_10', 0):.4f}")
        
        print("\nEvidence Metrics:")
        for k, v in evidence_metrics.items():
            print(f"  {k}: {v:.4f}")
        
        print(f"\nEvaluated questions (single-paper answerable with gold evidence): {retrieval_metrics.get('evaluated_questions', 0)}")
        print(f"Unsupported (multi-paper): {len([q for q in self.pilot_data['questions'] if q['requires_multi_paper']])}")
        
        return output

if __name__ == '__main__':
    import json
    import time
    import requests
    import os
    from typing import List
    from backend.app.db.session import engine
    from sqlalchemy import text
    
    evaluator = RetrievalEvaluator()
    results = evaluator.run()
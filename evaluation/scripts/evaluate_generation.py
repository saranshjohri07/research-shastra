#!/usr/bin/env python
"""
ResearchShastra Generation Evaluation - End-to-End RAG Pipeline
Evaluates answer generation, citations, and abstention on supported questions.
"""

import json
import time
import requests
import os
from typing import List, Dict, Any
from backend.app.db.session import engine
from sqlalchemy import text

API_BASE = "http://127.0.0.1:8000"
PILOT_PATH = "evaluation/datasets/pilot_v1.json"
EVIDENCE_MAP_PATH = "evaluation/results/gold_evidence_mapping.json"
RESULTS_DIR = "evaluation/results"

class GenerationEvaluator:
    def __init__(self):
        self.session = requests.Session()
        self.session.timeout = 120
        self.pilot_data = self.load_pilot()
        self.evidence_map = self.load_evidence_map()
        self.paper_key_to_id = self.build_paper_mapping()
    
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
    
    def is_supported_for_generation(self, q: Dict) -> bool:
        """Check if question is supported by Simple RAG (single-paper only)."""
        return not q['requires_multi_paper']
    
    def generate(self, paper_ids: List[str], question: str, top_k: int = 5) -> Dict:
        """Run full RAG pipeline for a question."""
        start_total = time.perf_counter()
        paper_id = paper_ids[0] if paper_ids else None
        
        if not paper_id:
            return {
                'question_id': '',
                'paper_scope': paper_ids,
                'answerable': False,
                'answer': None,
                'abstention_reason': 'No paper scope',
                'citations': [],
                'evidence': [],
                'retrieval_latency_ms': 0,
                'generation_latency_ms': 0,
                'end_to_end_latency_ms': 0,
                'error': 'No paper scope'
            }
        
        try:
            start_ret = time.perf_counter()
            resp = self.session.post(
                f"{API_BASE}/research/query",
                json={'paper_id': paper_id, 'question': question, 'top_k': top_k},
                timeout=120
            )
            retrieval_latency = (time.perf_counter() - start_ret) * 1000
            generation_latency = (time.perf_counter() - start_total) * 1000 - retrieval_latency
            end_to_end = (time.perf_counter() - start_total) * 1000
            
            if resp.status_code == 200:
                result = resp.json()
                return {
                    'question_id': '',
                    'paper_scope': paper_ids,
                    'answerable': result.get('answerable', False),
                    'answer': result.get('answer'),
                    'abstention_reason': result.get('abstention_reason'),
                    'citations': result.get('citations', []),
                    'evidence': result.get('evidence', []),
                    'retrieval_latency_ms': retrieval_latency,
                    'generation_latency_ms': max(0, generation_latency),
                    'end_to_end_latency_ms': end_to_end,
                }
            else:
                return {
                    'question_id': '',
                    'paper_scope': paper_ids,
                    'answerable': False,
                    'answer': None,
                    'abstention_reason': f"HTTP {resp.status_code}",
                    'citations': [],
                    'evidence': [],
                    'retrieval_latency_ms': retrieval_latency,
                    'generation_latency_ms': max(0, generation_latency),
                    'end_to_end_latency_ms': end_to_end,
                    'error': f"HTTP {resp.status_code}: {resp.text}"
                }
        except Exception as e:
            end_to_end = (time.perf_counter() - start_total) * 1000
            return {
                'question_id': '',
                'paper_scope': paper_ids,
                'answerable': False,
                'answer': None,
                'abstention_reason': f"Exception: {str(e)}",
                'citations': [],
                'evidence': [],
                'retrieval_latency_ms': 0,
                'generation_latency_ms': 0,
                'end_to_end_latency_ms': end_to_end,
                'error': str(e)
            }
    
    def run(self):
        print("Starting generation evaluation...")
        print(f"Dataset: {self.pilot_data['dataset_id']}")
        print(f"Questions: {len(self.pilot_data['questions'])}")
        
        generation_results = []
        supported_count = 0
        
        for i, q in enumerate(self.pilot_data['questions']):
            qid = q['question_id']
            paper_ids = [self.paper_key_to_id[pk] for pk in q['paper_scope']]
            
            print(f"\n[{i+1}/{len(self.pilot_data['questions'])}] {qid}: {q['question'][:60]}...")
            print(f"  Scope: {q['paper_scope']} -> {paper_ids}")
            print(f"  Expected: {q['expected_answerability']}")
            ref = (q['reference_answer'] or 'N/A').replace('\u2011', '-').replace('\u2013', '-').replace('\u2014', '-').replace('\u2018', "'").replace('\u2019', "'").replace('\u201c', '"').replace('\u201d', '"').encode('ascii', 'ignore').decode('ascii')
            print(f"  Reference: {ref[:80]}...")
            
            # Check if supported by Simple RAG
            if not self.is_supported_for_generation(q):
                reason = "multi-paper" if q['requires_multi_paper'] else "unknown"
                print(f"  SKIPPED: {reason} not supported by Simple RAG")
                generation_results.append({
                    'question_id': qid,
                    'paper_scope': paper_ids,
                    'supported': False,
                    'skip_reason': reason,
                    'expected_answerability': q['expected_answerability'],
                    'reference_answer': q['reference_answer'],
                    'abstention_reason': q['abstention_reason'],
                })
                continue
            
            supported_count += 1
            
            # Run generation
            gen = self.generate(paper_ids, q['question'], top_k=5)
            gen['question_id'] = qid
            gen['supported'] = True
            gen['expected_answerability'] = q['expected_answerability']
            gen['reference_answer'] = q['reference_answer']
            gen['reference_abstention_reason'] = q['abstention_reason']
            generation_results.append(gen)
            
            print(f"  Expected: {q['expected_answerability']}")
            print(f"  Actual:   {'answerable' if gen['answerable'] else 'unanswerable'}")
            print(f"  Abstention: {gen['abstention_reason']}")
            ans = gen['answer'] or 'None'
            ans_clean = ans.replace('\u2011', '-').replace('\u2013', '-').replace('\u2014', '-').replace('\u2018', "'").replace('\u2019', "'").replace('\u201c', '"').replace('\u201d', '"').encode('ascii', 'ignore').decode('ascii')
            print(f"  Answer: {ans_clean[:200]}...")
            print(f"  Citations: {len(gen['citations'])}, Evidence: {len(gen['evidence'])}")
            print(f"  Retrieval: {gen['retrieval_latency_ms']:.1f}ms, Gen: {gen['generation_latency_ms']:.1f}ms, E2E: {gen['end_to_end_latency_ms']:.1f}ms")
            if gen.get('error'):
                print(f"  ERROR: {gen['error']}")
        
        # Compute generation metrics
        supported_results = [r for r in generation_results if r.get('supported', False)]
        
        answerable_correct = 0
        citation_valid = 0
        citation_total = 0
        total_tokens = 0
        total_llm_calls = 0
        
        for r in supported_results:
            qid = r['question_id']
            expected = next((q for q in self.pilot_data['questions'] if q['question_id'] == qid), None)
            if not expected:
                continue
            
            exp_answerable = expected['expected_answerability'] == 'answerable'
            act_answerable = r['answerable']
            
            if exp_answerable == act_answerable:
                answerable_correct += 1
            
            # Citation validity
            cited_ids = set(c['evidence_id'] for c in r['citations'])
            evidence_ids = set(e['evidence_id'] for e in r['evidence'])
            if cited_ids.issubset(evidence_ids):
                citation_valid += 1
            citation_total += 1
        
        metrics = {
            'answerability_accuracy': answerable_correct / len(supported_results) if supported_results else 0,
            'citation_validity_rate': citation_valid / max(1, citation_total),
            'supported_questions': len(supported_results),
            'unsupported_questions': len(self.pilot_data['questions']) - supported_count,
        }
        
        # Save results
        os.makedirs(RESULTS_DIR, exist_ok=True)
        
        output = {
            'dataset': self.pilot_data['dataset_id'],
            'generation_results': generation_results,
            'metrics': metrics,
            'timestamp': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        }
        
        output_path = os.path.join(RESULTS_DIR, f'generation_baseline_{int(time.time())}.json')
        with open(output_path, 'w') as f:
            json.dump(output, f, indent=2, default=str)
        
        print(f"\n=== GENERATION RESULTS ===")
        print(f"Results saved to: {output_path}")
        print(f"Supported questions: {supported_count}")
        print(f"Unsupported (multi-paper): {len(self.pilot_data['questions']) - supported_count}")
        print(f"\nAnswerability Accuracy: {metrics['answerability_accuracy']:.4f}")
        print(f"Citation Validity Rate: {metrics['citation_validity_rate']:.4f}")
        
        return output

if __name__ == '__main__':
    import json
    import time
    import requests
    import os
    from typing import List
    from backend.app.db.session import engine
    from sqlalchemy import text
    
    evaluator = GenerationEvaluator()
    results = evaluator.run()
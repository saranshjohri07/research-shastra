"""
Dedicated unit tests for evaluation metric calculations.
These test the mathematical correctness of metric implementations independently of the RAG pipeline.
"""
import pytest
from typing import List, Set, Dict


def recall_at_k(retrieved: List[str], gold: Set[str], k: int) -> float:
    """Recall@K = |retrieved[:k] ∩ gold| / |gold|"""
    if not gold:
        return 0.0
    hits = len(set(retrieved[:k]) & gold)
    return hits / len(gold)


def precision_at_k(retrieved: List[str], gold: Set[str], k: int) -> float:
    """Precision@K = |retrieved[:k] ∩ gold| / k"""
    if k == 0:
        return 0.0
    hits = len(set(retrieved[:k]) & gold)
    return hits / k


def mrr(retrieved: List[str], gold: Set[str]) -> float:
    """MRR = 1 / rank of first relevant result, or 0 if none"""
    for rank, cid in enumerate(retrieved, 1):
        if cid in gold:
            return 1.0 / rank
    return 0.0


def evidence_f1(retrieved: List[str], gold: Set[str]) -> tuple:
    """Evidence Precision, Recall, F1 (macro-averaged per question style)"""
    retrieved_set = set(retrieved)
    gold_set = gold

    if not gold_set:
        return 0.0, 0.0, 0.0

    tp = len(retrieved_set & gold_set)
    fp = len(retrieved_set - gold_set)
    fn = len(gold_set - retrieved_set)

    prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0.0

    return prec, rec, f1


def macro_average(values: List[float]) -> float:
    """Macro average: mean of per-question values"""
    return sum(values) / len(values) if values else 0.0


# ============================================================
# Unit Tests
# ============================================================

class TestRecallAtK:
    def test_recall_at_1_perfect(self):
        assert recall_at_k(["A", "B", "C"], {"A"}, 1) == 1.0

    def test_recall_at_1_miss(self):
        assert recall_at_k(["B", "C", "A"], {"A"}, 1) == 0.0

    def test_recall_at_3_partial(self):
        assert recall_at_k(["B", "A", "C"], {"A", "B"}, 3) == 1.0

    def test_recall_at_k_greater_than_retrieved(self):
        assert recall_at_k(["A", "B"], {"A", "B", "C"}, 5) == 2/3

    def test_recall_empty_gold(self):
        assert recall_at_k(["A", "B"], set(), 3) == 0.0


class TestPrecisionAtK:
    def test_precision_at_1_perfect(self):
        assert precision_at_k(["A", "B"], {"A"}, 1) == 1.0

    def test_precision_at_1_miss(self):
        assert precision_at_k(["B", "C"], {"A"}, 1) == 0.0

    def test_precision_at_k_partial(self):
        assert precision_at_k(["A", "B", "C"], {"A", "B"}, 2) == 1.0

    def test_precision_at_k_zero(self):
        assert precision_at_k([], {"A"}, 0) == 0.0


class TestMRR:
    def test_mrr_first_position(self):
        assert mrr(["A", "B", "C"], {"A"}) == 1.0

    def test_mrr_second_position(self):
        assert mrr(["B", "A", "C"], {"A"}) == 0.5

    def test_mrr_third_position(self):
        assert mrr(["B", "C", "A"], {"A"}) == 1/3

    def test_mrr_not_found(self):
        assert mrr(["B", "C", "D"], {"A"}) == 0.0

    def test_mrr_multiple_relevant(self):
        # First relevant at position 2
        assert mrr(["B", "A", "C"], {"A", "C"}) == 0.5


class TestEvidenceF1:
    def test_f1_perfect_match(self):
        p, r, f1 = evidence_f1(["A", "B", "C"], {"A", "B", "C"})
        assert p == 1.0 and r == 1.0 and f1 == 1.0

    def test_f1_partial_overlap(self):
        # retrieved = ["A", "B", "C"], gold = {"A", "D"}
        # TP = 1 (A), FP = 2 (B, C), FN = 1 (D)
        # Precision = 1/3, Recall = 1/2, F1 = 2/5 = 0.4
        p, r, f1 = evidence_f1(["A", "B", "C"], {"A", "D"})
        assert abs(p - 1/3) < 0.01
        assert r == 0.5
        assert abs(f1 - 0.4) < 0.01

    def test_f1_no_overlap(self):
        p, r, f1 = evidence_f1(["A", "B", "C"], {"D", "E"})
        assert p == 0.0 and r == 0.0 and f1 == 0.0

    def test_f1_empty_retrieved(self):
        p, r, f1 = evidence_f1([], {"A", "B"})
        assert p == 0.0 and r == 0.0 and f1 == 0.0

    def test_f1_empty_gold(self):
        p, r, f1 = evidence_f1(["A", "B"], set())
        assert p == 0.0 and r == 0.0 and f1 == 0.0

    def test_f1_duplicate_retrieved_ids(self):
        # Duplicate retrieved IDs should be deduplicated
        p, r, f1 = evidence_f1(["A", "A", "B"], {"A", "B"})
        assert p == 1.0 and r == 1.0 and f1 == 1.0

    def test_f1_duplicate_gold_ids(self):
        # Gold set is a set, so duplicates not possible, but test robustness
        p, r, f1 = evidence_f1(["A", "B"], {"A", "B"})
        assert f1 == 1.0


class TestMacroAverage:
    def test_macro_average_basic(self):
        assert macro_average([1.0, 0.5, 0.0]) == 0.5

    def test_macro_average_empty(self):
        assert macro_average([]) == 0.0

    def test_macro_average_all_equal(self):
        assert macro_average([0.5, 0.5, 0.5]) == 0.5


class TestIntegration:
    def test_full_pipeline_single_question(self):
        """Test a full evaluation of a single question"""
        retrieved = ["chunk1", "chunk2", "chunk3", "chunk4", "chunk5"]
        gold = {"chunk1", "chunk3"}

        # Recall@K
        assert recall_at_k(["chunk1", "chunk2", "chunk3"], {"chunk1", "chunk3"}, 1) == 0.5
        assert recall_at_k(["chunk1", "chunk2", "chunk3"], {"chunk1", "chunk3"}, 3) == 1.0

        # Precision@K
        assert precision_at_k(["chunk1", "chunk2", "chunk3"], {"chunk1", "chunk3"}, 1) == 1.0
        assert precision_at_k(["chunk1", "chunk2", "chunk3"], {"chunk1", "chunk3"}, 3) == 2/3

        # MRR
        assert mrr(["chunk1", "chunk2", "chunk3"], {"chunk1", "chunk3"}) == 1.0

        # Evidence F1
        p, r, f1 = evidence_f1(["chunk1", "chunk2", "chunk3"], {"chunk1", "chunk3"})
        assert abs(p - 2/3) < 0.01
        assert r == 1.0
        assert abs(f1 - 0.8) < 0.01

    def test_duplicate_handling(self):
        """Duplicate IDs in retrieved list should be handled correctly"""
        # Duplicate chunk1 in retrieved list
        retrieved = ["A", "A", "B", "C"]
        gold = {"A", "B"}

        # precision_at_k uses set(retrieved[:k]) so duplicates are deduplicated
        # First 3 items: ["A", "A", "B"] -> set = {"A", "B"} -> hits=2 -> precision=2/3
        assert abs(precision_at_k(["A", "A", "B", "C"], {"A", "B"}, 3) - 2/3) < 0.01

        # Evidence F1 also deduplicates via set
        p, r, f1 = evidence_f1(["A", "A", "B"], {"A", "B"})
        assert p == 1.0 and r == 1.0 and f1 == 1.0

    def test_empty_gold_no_crash(self):
        """Empty gold set should return 0 for all metrics"""
        assert recall_at_k(["A", "B"], set(), 5) == 0.0
        assert precision_at_k(["A", "B"], set(), 2) == 0.0
        p, r, f1 = evidence_f1(["A", "B"], set())
        assert p == 0.0 and r == 0.0 and f1 == 0.0

    def test_empty_retrieved_no_crash(self):
        """Empty retrieved list should return 0 for all metrics"""
        assert recall_at_k([], {"A"}, 5) == 0.0
        assert precision_at_k([], {"A"}, 5) == 0.0
        p, r, f1 = evidence_f1([], {"A"})
        assert p == 0.0 and r == 0.0 and f1 == 0.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
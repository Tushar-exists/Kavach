import math

import pytest

from kavach.metrics import (
    evaluate,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)

RETRIEVED = ["a", "b", "c", "d", "e"]


def test_recall_basic():
    assert recall_at_k(RETRIEVED, {"b", "x"}, 3) == pytest.approx(0.5)


def test_recall_all_found():
    assert recall_at_k(RETRIEVED, {"a", "e"}, 5) == pytest.approx(1.0)


def test_recall_outside_k_does_not_count():
    assert recall_at_k(RETRIEVED, {"e"}, 4) == 0.0


def test_recall_empty_relevant():
    assert recall_at_k(RETRIEVED, set(), 3) == 0.0


def test_precision_basic():
    assert precision_at_k(RETRIEVED, {"b", "x"}, 3) == pytest.approx(1 / 3)


def test_precision_divides_by_k_even_if_short():
    assert precision_at_k(["a"], {"a"}, 5) == pytest.approx(0.2)


def test_rr_first_position():
    assert reciprocal_rank(RETRIEVED, {"a"}) == 1.0


def test_rr_third_position():
    assert reciprocal_rank(RETRIEVED, {"c", "e"}) == pytest.approx(1 / 3)


def test_rr_respects_k():
    assert reciprocal_rank(RETRIEVED, {"e"}, k=3) == 0.0


def test_rr_nothing_relevant():
    assert reciprocal_rank(RETRIEVED, {"zzz"}) == 0.0


def test_ndcg_perfect_order_is_one():
    assert ndcg_at_k(["a", "b", "c"], {"a": 2, "b": 1}, 3) == pytest.approx(1.0)


def test_ndcg_worked_example():
    # retrieved order: grade 0, grade 2, grade 1
    dcg = 0 / math.log2(2) + 2 / math.log2(3) + 1 / math.log2(4)
    idcg = 2 / math.log2(2) + 1 / math.log2(3)
    got = ndcg_at_k(["x", "a", "b"], {"a": 2, "b": 1}, 3)
    assert got == pytest.approx(dcg / idcg)


def test_ndcg_cut_at_k():
    # the only relevant doc is at position 3, k = 2 -> nothing counted
    assert ndcg_at_k(["x", "y", "a"], {"a": 1}, 2) == 0.0


def test_ndcg_no_relevant_docs():
    assert ndcg_at_k(["x", "y"], {}, 2) == 0.0


def test_evaluate_averages_and_missing_queries():
    run = {"q1": ["a", "b"], "q2": ["c", "d"]}
    qrels = {
        "q1": {"a": 1},        # found at 1
        "q2": {"d": 1},        # found at 2
        "q3": {"z": 1},        # missing from run -> all zeros
    }
    out = evaluate(run, qrels, k=2)
    assert set(out) == {"recall@2", "precision@2", "mrr@2", "ndcg@2"}
    assert out["recall@2"] == pytest.approx(2 / 3)
    assert out["mrr@2"] == pytest.approx((1 + 0.5 + 0) / 3)
    assert out["precision@2"] == pytest.approx((0.5 + 0.5 + 0) / 3)

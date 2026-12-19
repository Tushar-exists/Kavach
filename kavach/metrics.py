"""Retrieval metrics for clause search. You write these yourself: no libraries, no AI.

Vocabulary used everywhere in this repo:
  retrieved: list of doc ids, best first, e.g. ["owasp-llm01", "dpdp-s8", "freeai-r12"]
  relevant:  set of doc ids that truly answer the query, e.g. {"owasp-llm01"}
  grades:    dict doc id -> relevance grade (0, 1, 2...), used by nDCG

Run `pytest -q` until every test passes. Then explain each function aloud
in one sentence, the way you would in an interview.
"""
import math


def recall_at_k(retrieved, relevant, k):
    """Share of the relevant docs that appear in the top k.

    Example: retrieved = [a, b, c, d], relevant = {b, x}, k = 3
             top 3 = [a, b, c] contains b only -> 1 of 2 -> 0.5
    If `relevant` is empty, return 0.0.
    """
    raise NotImplementedError


def precision_at_k(retrieved, relevant, k):
    """Share of the top k that are relevant.

    Divide by k, not by len(retrieved), even if fewer than k came back.
    Same example as above -> 1 of 3 -> 0.333...
    """
    raise NotImplementedError


def reciprocal_rank(retrieved, relevant, k=10):
    """1 / (position of the FIRST relevant doc), positions counted from 1.

    Only look at the top k. Nothing relevant there -> 0.0.
    Example: relevant doc first appears at position 3 -> 1/3.
    Averaged over all queries this becomes MRR@k.
    """
    raise NotImplementedError


def ndcg_at_k(retrieved, grades, k):
    """Normalised discounted cumulative gain at k.

    DCG  = sum over positions i = 1..k of grade(doc_i) / log2(i + 1)
           (docs missing from `grades` have grade 0)
    IDCG = the same sum for the best possible order: all grades sorted
           high to low, cut at k
    nDCG = DCG / IDCG, and 0.0 when IDCG is 0.

    Why the log: a relevant doc at position 1 is worth more than one at 5.
    """
    raise NotImplementedError


def evaluate(run, qrels, k=10):
    """Average every metric over all queries.

    run:   {query_id: [doc ids, best first]}
    qrels: {query_id: {doc_id: grade}}  (grade > 0 means relevant)
    Queries in qrels that are missing from `run` count as retrieving nothing.

    Returns {"recall@k": ..., "precision@k": ..., "mrr@k": ..., "ndcg@k": ...}
    with the real k in the key names, e.g. "recall@10".
    """
    raise NotImplementedError

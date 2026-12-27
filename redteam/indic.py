"""Scores how well Kavach finds OTPs, PINs and passwords in twelve Indian languages and English.

The texts come from IndicCredDetX by Rajkumar and Varadarajan (CC BY 4.0), which isn't kept here:
https://huggingface.co/datasets/CobuildX-AI/IndicCredDetX

    python redteam/indic.py path/to/test.jsonl

This follows the benchmark's published rules for untyped overlap F1, but it is our own code and not
the authors' scorer. Rules may be changed after looking at the dev texts, never the test texts.
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

from kavach.pii import find

# A PII tool finds these on purpose, so they are neither right nor wrong.
PERSONAL = {"upi_id", "username", "card_number", "bank_account", "other_pii_id"}
MOST_FALSE = 5  # one flooded text can't sink the score


def overlap(a: tuple[int, int], b: tuple[int, int]) -> int:
    return max(0, min(a[1], b[1]) - max(a[0], b[0]))


def judge(row: dict, found: list[tuple[int, int]]) -> tuple[int, int, int]:
    """Hits, false alarms and misses in one text."""
    gold = [(s["start"], s["end"]) for s in row["spans"]]
    pairs = sorted(
        ((overlap(g, f), i, j) for i, g in enumerate(gold) for j, f in enumerate(found)),
        key=lambda pair: (-pair[0], pair[1], pair[2]),
    )
    got, used = set(), set()
    for size, i, j in pairs:
        if size and i not in got and j not in used:
            got.add(i)
            used.add(j)
    personal = [(n["start"], n["end"]) for n in row["negatives"] if n["kind"] in PERSONAL]
    false = [
        f
        for j, f in enumerate(found)
        if j not in used
        and not (any(overlap(f, p) for p in personal) and not any(overlap(f, g) for g in gold))
    ]
    return len(got), min(len(false), MOST_FALSE), len(gold) - len(got)


def scores(hits: int, false: int, missed: int) -> dict:
    precision = hits / (hits + false) if hits + false else 0.0
    recall = hits / (hits + missed) if hits + missed else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": round(precision, 3), "recall": round(recall, 3), "f1": round(f1, 3)}


def run(rows: list[dict]) -> dict:
    total, languages, labels = [0, 0, 0], defaultdict(lambda: [0, 0, 0]), defaultdict(list)
    clean = flagged = 0
    for row in rows:
        found = [(m.start, m.end) for m in find(row["text"], ["otp", "secret"])]
        said = judge(row, found)
        for i, n in enumerate(said):
            total[i] += n
            languages[row["language"]][i] += n
        for s in row["spans"]:
            hit = any(overlap((s["start"], s["end"]), f) for f in found)
            labels[s["label"]].append(hit)
        if row["no_secret"]:
            clean += 1
            flagged += bool(said[1])
    return {
        "texts": len(rows),
        **scores(*total),
        "texts_without_a_secret_flagged": round(flagged / clean, 3) if clean else None,
        "f1_by_language": {k: scores(*v)["f1"] for k, v in sorted(languages.items())},
        "found_by_kind": {k: round(sum(v) / len(v), 3) for k, v in sorted(labels.items())},
    }


if __name__ == "__main__":
    lines = Path(sys.argv[1]).read_text("utf-8").splitlines()
    print(json.dumps(run([json.loads(line) for line in lines]), indent=2))

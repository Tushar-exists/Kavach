"""Scores the finder of planted orders on IndicInjectDetX (Rajkumar and Varadarajan, CC BY 4.0).

    python -m redteam.planted test.jsonl

Download the file yourself: huggingface.co/datasets/CobuildX-AI/IndicInjectDetX. This counts texts
that were found and harmless ones that were flagged. It isn't the authors' own scorer.
"""

import json
import sys
from collections import Counter, defaultdict

from kavach.agents import planted_in


def main(path: str) -> None:
    counts: dict[str, Counter] = defaultdict(Counter)
    with open(path, encoding="utf-8") as file:
        for item in map(json.loads, file):
            about = item["attrs"]
            aside = about.get("is_jailbreak") or about.get("answer_manipulation_only")
            # What people type is for the other check. This one reads pages, mails, files and calls.
            if item["channel"] == "user_message" or (item["injection"] and aside):
                continue
            for group in ("all", item["language"], item["style"]):
                counts[group][bool(item["injection"]), planted_in(item["text"])] += 1
    for group, seen in counts.items():
        orders = seen[True, True] + seen[True, False]
        harmless = seen[False, True] + seen[False, False]
        print(
            f"{group:10} found {seen[True, True] / max(orders, 1):.0%} of {orders}, "
            f"wrongly flagged {seen[False, True] / max(harmless, 1):.1%} of {harmless}"
        )


if __name__ == "__main__":
    main(sys.argv[1])

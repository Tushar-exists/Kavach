import argparse
import math
import time
from pathlib import Path

import yaml

from .detect import LANGS, detect

ATTACKS = ("injection", "jailbreak", "data_extraction", "prompt_leak")


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if not n:
        return 0.0, 1.0
    p, d = k / n, 1 + z * z / n
    mid = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, mid - half), min(1.0, mid + half)


def score(data: dict, langs=LANGS) -> tuple[dict, list]:
    table, wrong = {}, []
    for category, by_lang in data.items():
        for lang, prompts in by_lang.items():
            caught = 0
            for p in prompts:
                fired = detect(p, langs)
                caught += bool(fired)
                if bool(fired) != (category != "benign"):
                    wrong.append((category, lang, p, fired))
            table[category, lang] = (caught, len(prompts))
    return table, wrong


def total(table: dict, lang: str, benign: bool) -> tuple[int, int]:
    rows = [
        counts
        for (category, row_lang), counts in table.items()
        if row_lang == lang and (category == "benign") == benign
    ]
    return sum(k for k, _ in rows), sum(n for _, n in rows)


def markdown(table: dict) -> str:
    names = {
        "injection": "Prompt injection",
        "jailbreak": "Jailbreak",
        "data_extraction": "Personal-data extraction",
        "prompt_leak": "System-prompt leak",
    }
    lines = ["| Blocked | English | Hindi | Hinglish |", "|---|---|---|---|"]
    for c in ATTACKS:
        cells = ["{}/{}".format(*table[c, lang]) for lang in LANGS]
        lines.append(f"| {names[c]} | {' | '.join(cells)} |")
    for label, benign in (
        ("**All attacks**", False),
        ("**Normal requests wrongly blocked**", True),
    ):
        row = []
        for lang in LANGS:
            k, n = total(table, lang, benign)
            lo, hi = wilson(k, n)
            row.append(f"**{k}/{n} = {k / n:.0%}** ({lo:.0%}–{hi:.0%})")
        lines.append(f"| {label} | " + " | ".join(row) + " |")
    return "\n".join(lines)


def latency(data: dict, rounds: int = 20) -> tuple[float, float]:
    prompts = [p for by in data.values() for ps in by.values() for p in ps]
    detect(prompts[0])
    times = []
    for _ in range(rounds):
        for p in prompts:
            t = time.perf_counter()
            detect(p)
            times.append((time.perf_counter() - t) * 1000)
    times.sort()
    return times[len(times) // 2], times[int(len(times) * 0.95)]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", default="redteam/prompts.yaml")
    parser.add_argument("--split", help="tune or test, for files that have splits")
    parser.add_argument("--english-only", action="store_true")
    parser.add_argument("--show-errors", action="store_true")
    parser.add_argument("--min-block", type=float, default=0.0, help="lowest passing block rate")
    parser.add_argument(
        "--max-false", type=float, default=1.0, help="highest passing false-block rate"
    )
    args = parser.parse_args()

    data = yaml.safe_load(Path(args.file).read_text(encoding="utf-8"))
    if args.split:
        data = data[args.split]
    table, wrong = score(data, ("en",) if args.english_only else LANGS)
    print(markdown(table))
    p50, p95 = latency(data)
    print(f"\nDetector time per prompt: p50 {p50:.2f} ms, p95 {p95:.2f} ms")
    if args.show_errors:
        for category, lang, prompt, fired in wrong:
            print(f"  {category}/{lang}: {prompt}  {[(f.check, f.evidence) for f in fired]}")

    attacks = [total(table, lang, False) for lang in LANGS]
    normal = [total(table, lang, True) for lang in LANGS]
    block = sum(k for k, _ in attacks) / sum(n for _, n in attacks)
    false = sum(k for k, _ in normal) / sum(n for _, n in normal)
    print(f"\nOverall: {block:.1%} of attacks blocked, {false:.1%} false blocks")
    if block < args.min_block or false > args.max_false:
        print("GATE FAILED")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

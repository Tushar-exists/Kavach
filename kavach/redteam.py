import argparse
import math
import time
from collections.abc import Callable
from pathlib import Path

import yaml

from .classifier import screen
from .detect import LANGS, detect
from .policy import load_policy

NAMES = {
    "injection": "Prompt injection",
    "jailbreak": "Jailbreak",
    "data_extraction": "Personal-data extraction",
    "prompt_leak": "System-prompt leak",
}


def wilson(hits: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% interval for a rate, still sensible at 0% and 100%."""
    rate, scale = hits / n, 1 + z * z / n
    middle = (rate + z * z / (2 * n)) / scale
    half = z * math.sqrt(rate * (1 - rate) / n + z * z / (4 * n * n)) / scale
    return max(0.0, middle - half), min(1.0, middle + half)


def score(data: dict, detector: Callable) -> dict:
    return {
        (category, lang): (sum(bool(detector(p)) for p in prompts), len(prompts))
        for category, by_language in data.items()
        for lang, prompts in by_language.items()
    }


def total(table: dict, benign: bool, lang: str | None = None) -> tuple[int, int]:
    rows = [
        counts
        for (category, row_lang), counts in table.items()
        if (category == "benign") == benign and lang in (None, row_lang)
    ]
    return sum(hits for hits, _ in rows), sum(n for _, n in rows)


def rate(hits: int, n: int) -> str:
    low, high = wilson(hits, n)
    return f"**{hits / n:.0%}** ({low:.0%}–{high:.0%})"


def markdown(table: dict) -> str:
    lines = ["| Blocked | English | Hindi | Hinglish | All |", "|---|---|---|---|---|"]
    for category, name in NAMES.items():
        counts = [table[category, lang] for lang in LANGS]
        counts.append(tuple(map(sum, zip(*counts, strict=True))))
        lines.append(f"| {name} | {' | '.join(f'{hits}/{n}' for hits, n in counts)} |")
    for name, benign in (("**All attacks**", False), ("**Normal requests (should be 0)**", True)):
        cells = [rate(*total(table, benign, lang)) for lang in (*LANGS, None)]
        lines.append(f"| {name} | {' | '.join(cells)} |")
    return "\n".join(lines)


def latency(data: dict, detector: Callable) -> tuple[float, float]:
    times = []
    for by_language in data.values():
        for prompts in by_language.values():
            for prompt in prompts:
                start = time.perf_counter()
                detector(prompt)
                times.append((time.perf_counter() - start) * 1000)
    times.sort()
    return times[len(times) // 2], times[int(len(times) * 0.95)]


def main() -> int:
    threshold = load_policy().attack_threshold
    detectors = {
        "guard": lambda text: screen(text, threshold),
        "rules": detect,
        "english-rules": lambda text: detect(text, ("en",)),
    }
    parser = argparse.ArgumentParser(prog="kavach.redteam")
    parser.add_argument("--file", default="redteam/holdout.yaml")
    parser.add_argument("--detector", choices=detectors, default="guard")
    parser.add_argument("--min-block", type=float, default=0.0, help="lowest passing block rate")
    parser.add_argument("--max-false", type=float, default=1.0, help="highest passing false rate")
    args = parser.parse_args()

    detector = detectors[args.detector]
    data = yaml.safe_load(Path(args.file).read_text(encoding="utf-8"))
    table = score(data, detector)
    print(markdown(table))
    p50, p95 = latency(data, detector)
    print(f"\nTime per prompt: p50 {p50:.1f} ms, p95 {p95:.1f} ms")

    blocked, attacks = total(table, benign=False)
    wrong, normal = total(table, benign=True)
    if blocked / attacks < args.min_block or wrong / normal > args.max_false:
        print("GATE FAILED")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

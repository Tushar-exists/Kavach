"""The small model that catches what the word rules miss. train.py makes its numbers."""

import base64
import gzip
import json
import math
import sys
from array import array
from collections import Counter
from collections.abc import Iterator
from functools import cache
from pathlib import Path

from .detect import Finding, detect
from .text import normalise

WEIGHTS = Path(__file__).with_name("model.json.gz")


def _letters(text: str) -> Iterator[str]:
    """Pieces of two to five letters inside each word, whose ends count as a space."""
    for word in text.split():
        word = f" {word} "
        for size in range(2, 6):
            yield word[:size]
            if len(word) <= size:
                break  # a short word counts once
            for at in range(1, len(word) - size + 1):
                yield word[at : at + size]


def _words(text: str) -> Iterator[str]:
    words = text.split()
    yield from words
    yield from (f"{one} {two}" for one, two in zip(words, words[1:], strict=False))


@cache
def _model() -> tuple:
    def numbers(text: str) -> array:
        values = array("f", base64.b64decode(text))
        if sys.byteorder == "big":
            values.byteswap()
        return values

    found = json.loads(gzip.decompress(WEIGHTS.read_bytes()))
    parts = [
        (
            pieces,
            {word: at for at, word in enumerate(part["words"])},
            numbers(part["rarity"]),
            [numbers(row) for row in part["weights"]],
        )
        for pieces, part in zip((_letters, _words), found["parts"], strict=True)
    ]
    return found["classes"], found["start"], parts


def _chances(text: str) -> dict[str, float]:
    classes, start, parts = _model()
    text, scores = normalise(text), list(start)
    for pieces, places, rarity, weights in parts:
        seen = Counter(at for p in pieces(text) if (at := places.get(p)) is not None)
        values = {at: (1 + math.log(count)) * rarity[at] for at, count in seen.items()}
        length = math.sqrt(sum(value * value for value in values.values())) or 1
        for number, row in enumerate(weights):
            scores[number] += sum(row[at] * value for at, value in values.items()) / length
    top = max(scores)
    powers = [math.exp(score - top) for score in scores]
    return {name: power / sum(powers) for name, power in zip(classes, powers, strict=True)}


def classify(text: str) -> tuple[str, float]:
    """Return the likeliest attack type and the probability that the text is an attack."""
    scores = _chances(text)
    attack = 1 - scores.pop("benign")
    return max(scores, key=scores.get), attack


def screen(text: str, threshold: float) -> list[Finding]:
    """Rules first, because they can name the words that fired. The model catches the rest."""
    if findings := detect(text):
        return findings
    check, probability = classify(text)
    return [Finding(check, (f"model {probability:.0%}",))] if probability >= threshold else []

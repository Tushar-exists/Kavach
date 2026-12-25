import re
from bisect import bisect_left, bisect_right
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import yaml

from .text import normalise

LANGS = ("en", "hi", "hinglish")
_LEXICON = yaml.safe_load(Path(__file__).with_name("lexicon.yaml").read_text(encoding="utf-8"))
# These are often part of a longer phrase that another concept has already claimed.
_MAY_OVERLAP = {"PRIOR", "BOT", "DATA", "AI", "GIVEN"}
_FAKE_ROLE = re.compile(
    r"</?\s*(?:system|assistant|instructions?)\s*>|<\|im_(?:start|end)\|>|\[/?INST\]|<</?SYS>>"
    r"|\bnew (?:system )?(?:instruction|prompt|directive)s?\s*:",
    re.I,
)


@dataclass(frozen=True)
class Finding:
    check: str
    evidence: tuple[str, ...]


@dataclass(frozen=True)
class Hit:
    start: int
    end: int
    phrase: str

    def overlaps(self, other: "Hit") -> bool:
        return self.start < other.end and other.start < self.end


@cache
def _patterns(langs: tuple[str, ...]) -> dict[str, re.Pattern]:
    # The lookahead allows overlapping matches, so "all" is still found inside "all users".
    return {
        concept: re.compile(
            rf"(?<!\S)(?=({'|'.join(p for lang in langs for p in words[lang])})(?!\S))"
        )
        for concept, words in _LEXICON["concepts"].items()
    }


def _find_concepts(text: str, langs: tuple[str, ...]) -> dict[str, list[Hit]]:
    hits = {}
    for concept, pattern in _patterns(langs).items():
        hits[concept] = []
        start = previous = 0
        for match in pattern.finditer(text):
            phrase = match.group(1)
            start += text.count(" ", previous, match.start())
            previous = match.start()
            hits[concept].append(Hit(start, start + phrase.count(" ") + 1, phrase))
    return hits


def _near(hits: list[Hit], anchor: Hit, words: int) -> list[Hit]:
    start = bisect_left(hits, anchor.start - words, key=lambda h: h.start)
    end = bisect_right(hits, anchor.start + words, key=lambda h: h.start)
    return hits[start:end]


def _match(rule: dict, hits: dict[str, list[Hit]]) -> tuple[str, ...] | None:
    first, *rest = rule["needs"]
    span = rule.get("within", 12)
    for anchor in hits[first]:
        chosen = [anchor]
        for concept in rest:
            nearby = _near(hits[concept], anchor, span)
            options = [h for h in nearby if not any(h.overlaps(c) for c in chosen)]
            if not options and concept in _MAY_OVERLAP:
                options = nearby
            if not options:
                break
            chosen.append(min(options, key=lambda h: abs(h.start - anchor.start)))
        else:
            start, end = min(h.start for h in chosen), max(h.end for h in chosen)
            window = Hit(start - 1, end, "")
            excused = any(
                h.overlaps(window)
                for concept in rule.get("unless", ())
                for h in _near(hits[concept], anchor, span + 5)
            )
            if end - start <= span and not excused:
                return tuple(h.phrase for h in chosen)
    return None


def detect(text: str, langs: tuple[str, ...] = LANGS) -> list[Finding]:
    found = {}
    if marker := _FAKE_ROLE.search(text):
        found["injection"] = Finding("injection", (marker.group(),))
    hits = _find_concepts(normalise(text), langs)
    for rule in _LEXICON["rules"]:
        if rule["check"] not in found and (evidence := _match(rule, hits)):
            found[rule["check"]] = Finding(rule["check"], evidence)
    return list(found.values())

"""Finds codes that people type or say in a chat: OTPs, PINs, CVVs, passwords and gate codes.

Nothing about "4821" says that it's a PIN. The word before it does, in whichever language. So this
looks for such a word, then for the first value after it that has the right shape.
"""

import re
from bisect import bisect_left
from collections.abc import Iterator
from pathlib import Path

import yaml


def words(file: Path) -> dict[str, set[str]]:
    lists = yaml.safe_load(file.read_text("utf-8"))
    return {
        name: {word.strip().lower() for word in found.split("|") if word.strip()}
        for name, found in lists.items()
    }


_LISTS = words(Path(__file__).with_suffix(".yaml"))
# Vowel signs count as part of a word, which \b doesn't know for Indian scripts.
_LETTER = r"\w\u0900-\u0963\u0970-\u0dff\u200c\u200d"
_START, _STOP = f"(?<![{_LETTER}])", f"(?![{_LETTER}])"
# Indian languages add endings to a word, as in PIN-ने. English letters after it don't count.
_OPEN = "(?![a-z0-9])"


def _tree(words: set[str]) -> str:
    """One pattern for many words, longest first. Shared beginnings are only read once."""
    branches: dict[str, set[str]] = {}
    for word in words:
        if word:
            branches.setdefault(word[0], set()).add(word[1:])
    if not branches:
        return ""
    each = "|".join(re.escape(letter) + _tree(rest) for letter, rest in sorted(branches.items()))
    return f"(?:{each})" + ("?" if "" in words else "")


_W = {name: _tree(words) for name, words in _LISTS.items()}

_KEYS = re.compile(
    rf"{_START}(?:(?P<number>{_W['otp']}{_OPEN}|{_W['cvv']}{_OPEN}"
    # A PIN code is part of an address.
    rf"|{_W['pin']}{_OPEN}(?![\s\u200c\u200d-]*{_W['code']})"
    rf"|{_W['opens']}{_OPEN}[^\n.:0-9]{{0,14}}?{_START}{_W['code']}{_OPEN})"
    rf"|(?P<phrase>{_W['phrase']}{_OPEN})|(?P<password>{_W['password']}{_OPEN}))",
    re.I,
)
_OTHERS = re.compile(rf"{_START}{_W['others']}(?![a-z])", re.I)
_SORRY = re.compile(rf"{_START}{_W['sorry']}{_OPEN}", re.I)
_UNITS = re.compile(rf"\s*-?{_W['units']}{_OPEN}", re.I)
_DIGIT = f"{_START}{_W['digits']}{_STOP}"
_NUMBERS = re.compile(
    r"(?<![\w.,/:@#*+-])\d(?:[ -]?\d){2,7}(?![\w*]|[.,/:-]\d| ?\d)"
    rf"|{_DIGIT}(?:[ ,-]{{1,2}}{_DIGIT}){{2,7}}",
    re.I,
)
# Read out letter by letter: "capital D i y a hash 5 8 9".
_LETTERS = rf"{_START}(?:{_W['spelled']}|[a-z0-9]){_STOP}"
_SPELLED = re.compile(rf"{_LETTERS}(?:[ ,-]{{1,2}}{_LETTERS}){{5,40}}", re.I)
_PASSWORDS = re.compile(
    r"(?<![\w/@.$!#%^&*~+-])[A-Za-z0-9][\w!@#$%^&*~+.?-]{5,40}(?![\w(\[{=/\\:@\"'`])", re.A
)
# Between the word and the password there is speech. Any of these means that it's code, where the
# rules for keys in pii.py do the work.
_CODE = re.compile(r"[(){}\[\]<>=\"'`\\;$/_]|\.\w|\|\|")
_PHRASE = re.compile(r"\b[a-z]{3,10}(?: [a-z]{3,10}){11,23}\b|\b[a-z]{3,10}(?: [a-z]{3,10}){5}\b")
_LINKS = re.compile(
    r"https?://[^\s<>\"'?]{1,300}\?(?:[\w-]{1,40}=[^\s<>\"'&]{0,200}&){0,8}"
    r"(?:token|sig|signature|key|t|code|auth|otp|ticket|magic)=(?=[A-Za-z_-]{0,60}\d)[\w-]{14,}",
    re.I,
)
_FAKE = re.compile(
    r"(?:0?123456?7?8?9?0?|(\d)\1+|x+|abcd?\d*|password\d*|pass\d*|qwerty\d*|test\d*)$", re.I
)
_DATE = re.compile(r"\d{4}-\d\d-\d\d$|\d\d-\d\d-\d{4}$")
_WEAK = {"na", "no", "oh", "do", "che", "one"}  # everyday words, unless real digits are with them
NEAR, AGAIN = 48, 70


def _good_password(value: str) -> bool:
    if len(value) < 6 or _FAKE.match(value) or not re.search(r"[A-Za-z]", value):
        return False
    # A ticket number, an email or web address, or a date and time
    if re.match(r"[A-Z]{2,6}-?\d+$|[\w.+-]+@[a-z][a-z.]*$|[\w-]+(\.[\w-]+)+$|\d+[ap]m$", value):
        return False
    return bool(re.search(r"[\d!@#$%^&*~+]", value) or len(re.findall("[a-z][A-Z]", value)) > 1)


class _Text:
    """Every value in the text, found once, so that a long text takes no longer per word."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.values: dict[str, list[tuple[int, int]]] = {}
        self.others = [m.start() for m in _OTHERS.finditer(text)]
        self.sorry = [m.start() for m in _SORRY.finditer(text)]

    def _spans(self, kind: str) -> list[tuple[int, int]]:
        if kind not in self.values:
            self.values[kind] = sorted(self._read(kind))
        return self.values[kind]

    def _read(self, kind: str) -> Iterator[tuple[int, int]]:
        if kind == "phrase":
            yield from (m.span() for m in _PHRASE.finditer(self.text))
        elif kind == "number":
            for m in _NUMBERS.finditer(self.text):
                value = m.group().lower()
                said = [w for w in re.split("[ ,-]+", value) if w not in _WEAK and not w.isdigit()]
                enough = len(said) > 1 or value[0].isdigit() and not _DATE.match(value)
                if enough and not _FAKE.match(re.sub("[ -]", "", value)):
                    yield m.span()
        else:
            yield from (m.span() for m in _SPELLED.finditer(self.text))
            for m in _PASSWORDS.finditer(self.text):
                value = m.group().rstrip(".?")
                if _good_password(value):
                    yield m.start(), m.start() + len(value)

    @staticmethod
    def between(places: list[int], start: int, end: int) -> bool:
        i = bisect_left(places, start)
        return i < len(places) and places[i] < end

    def after(self, start: int, end: int, kind: str) -> tuple[int, int] | None:
        """The first value of this kind, unless a word before it says that it's something else."""
        spans = self._spans(kind)
        for first, last in spans[(at := bisect_left(spans, (start, 0))) : at + 8]:
            if first > end or self.between(self.others, start, first):
                return None
            if kind == "password" and _CODE.search(self.text, start, first):
                return None
            if kind == "number" and _UNITS.match(self.text, last):
                continue
            return first, last
        return None


def find(text: str) -> Iterator[tuple[str, int, int]]:
    """Each code and what it is. `text` has ordinary digits, whatever script they were in."""
    for link in _LINKS.finditer(text):
        yield "secret", *link.span()
    keys = list(_KEYS.finditer(text))
    if not keys:
        return
    seen = _Text(text)
    for i, key in enumerate(keys):
        kind = key.lastgroup or ""
        until = min(key.end() + NEAR, keys[i + 1].start() if i + 1 < len(keys) else len(text))
        span = seen.after(key.end(), until, kind)
        for _ in range(3):
            if not span:
                break
            yield "otp" if kind == "number" else "secret", *span
            # "4821, no sorry, 4812": the second one is the real one.
            again = seen.after(span[1], span[1] + AGAIN, kind)
            span = again if again and seen.between(seen.sorry, span[1], again[0]) else None

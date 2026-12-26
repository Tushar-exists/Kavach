import re
import unicodedata
from dataclasses import dataclass, field

# Verhoeff checksum tables.
_D = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
    [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
    [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
    [4, 0, 1, 2, 3, 9, 5, 6, 7, 8],
    [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
    [6, 5, 9, 8, 7, 1, 0, 4, 3, 2],
    [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
    [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
    [9, 8, 7, 6, 5, 4, 3, 2, 1, 0],
]
_P = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
    [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
    [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
    [9, 4, 5, 3, 1, 2, 6, 8, 7, 0],
    [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
    [2, 7, 9, 3, 8, 0, 6, 4, 1, 5],
    [7, 0, 4, 6, 9, 1, 3, 2, 5, 8],
]


def verhoeff_ok(digits: str) -> bool:
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


def luhn_ok(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2:
            n = n * 2 - 9 if n > 4 else n * 2
        total += n
    return total % 10 == 0


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


# The formats providers use for their keys. Also read by the scanner.
SECRETS = {
    "Anthropic key": r"sk-ant-[\w-]{20,}",
    "OpenAI key": r"sk-(?!ant-)(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}",
    "Google key": r"AIza[\w-]{35}",
    "Hugging Face token": r"hf_[A-Za-z0-9]{30,}",
    "Groq key": r"gsk_[A-Za-z0-9]{40,}",
    "AWS access key": r"AKIA[A-Z0-9]{16}",
    "GitHub token": r"(?:ghp_[A-Za-z0-9]{36}|github_pat_\w{60,})",
}
# Earlier kinds claim their span first.
_PATTERNS = {
    "secret": (
        re.compile(
            rf"(?<![\w-])(?:{'|'.join(SECRETS.values())})"
            r"|-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
            re.S,
        ),
        None,
    ),
    "email": (re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), None),
    "card": (
        re.compile(r"(?<![\d+])\d(?:[ -]?\d){12,18}(?!\d)", re.ASCII),
        lambda s: luhn_ok(_digits(s)) and len(set(_digits(s))) > 1,
    ),
    "aadhaar": (
        re.compile(r"(?<!\d)[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}(?!\d)", re.ASCII),
        lambda s: verhoeff_ok(_digits(s)),
    ),
    "pan": (re.compile(r"\b[A-Z]{3}[ABCFGHJLPT][A-Z]\d{4}[A-Z]\b", re.I | re.ASCII), None),
    "phone": (
        re.compile(
            r"(?<![\d+])(?:\+?91[ -]?|0)?[6-9]"
            r"(?:\d{9}|\d{4}[ -]\d{5}|\d{2}[ -]\d{3}[ -]\d{4})(?!\d)",
            re.ASCII,
        ),
        None,
    ),
}


def _ascii_digits(text: str) -> str:
    return "".join(
        str(unicodedata.digit(c)) if c.isdigit() and not c.isascii() else c for c in text
    )


@dataclass(frozen=True)
class Match:
    kind: str
    start: int
    end: int


def find(text: str, kinds) -> list[Match]:
    plain, taken = _ascii_digits(text), []
    for kind, (pattern, valid) in _PATTERNS.items():
        if kind == "secret" and kind not in kinds:
            continue
        for m in pattern.finditer(plain):
            if valid and not valid(m.group()):
                continue
            if any(m.start() < t.end and t.start < m.end() for t in taken):
                continue
            taken.append(Match(kind, m.start(), m.end()))
    return sorted((t for t in taken if t.kind in kinds), key=lambda t: t.start)


@dataclass
class Vault:
    kinds: list[str]
    prefix: str = ""
    values: dict[str, str] = field(default_factory=dict)
    _tokens: dict[tuple[str, str], str] = field(default_factory=dict)

    def mask(self, text: str) -> str:
        out, last = [], 0
        for m in find(text, self.kinds):
            original = text[m.start : m.end]
            key = (m.kind, self._key(m.kind, original))
            if key not in self._tokens:
                n = sum(k == m.kind for k, _ in self._tokens) + 1
                token = f"<{self.prefix}{m.kind.upper()}_{n}>"
                self._tokens[key] = token
                self.values[token] = original
            out += [text[last : m.start], self._tokens[key]]
            last = m.end
        return "".join(out) + text[last:]

    def restore(self, text: str, kinds=None) -> str:
        wanted = [t for (kind, _), t in self._tokens.items() if kinds is None or kind in kinds]
        if not wanted:
            return text
        pattern = "|".join(re.escape(t) for t in wanted)
        return re.sub(pattern, lambda m: self.values[m.group()], text)

    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for kind, _ in self._tokens:
            out[kind] = out.get(kind, 0) + 1
        return out

    @staticmethod
    def _key(kind: str, value: str) -> str:
        if kind == "secret":
            return value
        if kind in ("email", "pan"):
            return value.lower()
        digits = _digits(_ascii_digits(value))
        return digits[-10:] if kind == "phone" else digits

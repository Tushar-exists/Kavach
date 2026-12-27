import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field

from . import spoken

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
    # A digit is needed, or CSS classes such as sk-loading-indicator would count.
    "OpenAI key": r"sk-(?:(?:proj|svcacct|admin)-(?=[\w-]*\d)[\w-]{20,}"
    r"|or-v1-[0-9a-f]{40,}|(?=[A-Za-z]*\d)[A-Za-z0-9]{20,})",
    "Google key": r"AIza[\w-]{35}",
    "Hugging Face token": r"hf_[A-Za-z0-9]{30,}",
    "Groq key": r"gsk_[A-Za-z0-9]{40,}",
    "AWS access key": r"A(?:KI|SI)A[A-Z0-9]{16}",
    "GitHub token": r"(?:gh[opsur]_[A-Za-z0-9]{36}|github_pat_\w{60,})",
    "GitLab token": r"gl(?:pat|dt|rt|ptt)-(?=[\w-]*\d)[\w-]{20,}",
    "Stripe key": r"(?:[sr]k_(?:live|test)_[A-Za-z0-9]{16,}|whsec_[A-Za-z0-9+/]{24,})",
    "Slack token": r"(?:xox[abeoprs]-(?=[\w-]*\d)[\w-]{10,}|xapp-\d-[\w-]{20,})",
    "npm token": r"npm_[A-Za-z0-9]{36}",
    "SendGrid key": r"SG\.[\w-]{22}\.[\w-]{43}",
    "Service token": r"(?:dop_v1_|shp(?:at|ss|ca)_|dapi|lin_api_|ntn_|sbp_|pypi-|dckr_pat_|hvs\."
    r"|pplx-|xai-|r8_|tvly-|lsv2_|pcsk_|GOCSPX-|ya29\.|AGE-SECRET-KEY-)(?=[\w-]*\d)[\w-]{20,}",
}
# These have no format of their own, so what stands around the value gives it away.
_NAMED = (
    r"(?:pass(?:word|wd|phrase|code)?|secret|token"
    r"|(?:secret|access|api|private|signing|encryption|auth)[_-]?key)"
)
# The start of a line. Some agents number the lines of a file they read.
_LINE = r"^[ \t]*(?:\d+[→\t][ \t]*)?"
_CODE = r"(?![$<%]|\S*(?:\$[{(]|environ|getenv|process\.env))"  # it only says where the value is
_IN_CONTEXT = re.compile(
    # postgres://app:PASSWORD@host. The example that every tutorial uses on localhost can stay.
    r"\b[a-z][a-z0-9+.-]{1,30}://(?P<user>[^\s:/@'\"<>]*):(?!(?P=user)@(?:localhost|127\.0\.0\.1)\b)"
    r"(?P<url>[^\s/@'\"<>${}]{3,})@"
    r"|(?i:aws_?secret_?(?:access_?)?key[\"']?\s*[=:]\s*[\"']?)(?P<aws>[A-Za-z0-9/+]{40})(?![\w/+])"
    r"|(?P<hook>https://hooks\.slack\.com/services/[\w/]{20,})"
    r"|(?P<jwt>\beyJ[\w-]{10,}\.eyJ[\w-]{10,}\.[\w-]{10,})"
    r"|(?i:\b(?:bearer|basic)[ ]+)(?P<header>(?=[\w.~+/-]*\d)[\w.~+/-]{20,}=*)"
    # API_KEY=value in a .env file
    rf"|{_LINE}(?:(?:export|set)[ \t]+)?[A-Z0-9_]*{_NAMED.upper()}="
    rf"(?:\"(?P<env2>{_CODE}[^\"\n]{{6,}})\"|'(?P<env1>[^'\n]{{6,}})'|(?P<env>{_CODE}[^\s\"'`]{{6,}}))"
    # SUPABASE_KEY=value. Other keys, such as SORT_KEY=name, are short words without a digit.
    rf"|{_LINE}(?:(?:export|set)[ \t]+)?[A-Z0-9_]*(?:KEY|PAT|PWD|CREDENTIALS?)=[\"']?{_CODE}"
    r"(?P<key>(?=\S*\d)[^\s\"'`]{8,}|[^\s\"'`]{20,})"
    # supabaseKey: "value", if the value is as random as a key
    r"|(?i:key)[\"']?[ \t]*(?:=>|:=|[:=])[ \t]*[\"'](?P<random>[0-9a-f]{32,}"
    r"|(?=[\w+/=-]*\d)(?=[\w+/=-]*[a-z])(?=[\w+/=-]*[A-Z])[\w+/=-]{24,})(?=[\"'])"
    # "password": "value" in settings or code. A digit is needed, or labels would count.
    rf"|(?i:{_NAMED})[\"']?[ \t]*(?:=>|:=|[:=])[ \t]*(?P<mark>[\"'])"
    r"(?P<quoted>(?=[^\"'\s]*\d)[^\"'\s$<>{}]{8,})(?P=mark)"
    # password: value on a line of its own. Types such as Uint8Array are left alone.
    rf"|{_LINE}(?:-[ ])?(?i:[\w.-]{{0,60}}{_NAMED})(?::[ \t]+|=)(?![A-Z][a-z]+\d+[A-Z])"
    r"(?P<line>(?=\S*\d)[^\s\"'`$<>(){}\[\],;]{8,})[ \t]*(?:\#.*)?$",
    re.M,
)
# "482913 is your OTP". When the word comes first, spoken.py finds the value.
_OTP = re.compile(
    r"(?<![\w.,/-])(?P<before>\d{3}[ -]\d{3}|\d{4,8})(?![\w.,/-])\s*(?:is|=|-|:|hai|है)\s*"
    r"(?:your|the|my|mera|aapka|आपका|मेरा)?\s*[\w ]{0,20}?"
    r"(?i:\b(?:otp|one[- ]time (?:password|code|pin)|verification code|cvv|m?pin)\b|ओटीपी)"
)
# Earlier kinds claim their span first.
_PATTERNS = [
    (
        "secret",
        re.compile(
            rf"(?<![\w-])(?:{'|'.join(SECRETS.values())})"
            r"|-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----",
            re.S,
        ),
        None,
    ),
    ("secret", _IN_CONTEXT, None),
    (
        "iban",
        re.compile(r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){2,7}(?:[ ]?[A-Z0-9]{1,3})?\b"),
        lambda s: iban_ok(s),
    ),
    ("ssn", re.compile(r"(?<![\w.-])(?!000|666|9)\d{3}-(?!00)\d\d-(?!0000)\d{4}(?![\w-])"), None),
    ("email", re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+"), None),
    (
        "card",
        re.compile(r"(?<![\d+])\d(?:[ -]?\d){12,18}(?!\d)", re.ASCII),
        lambda s: luhn_ok(_digits(s)) and len(set(_digits(s))) > 1,
    ),
    (
        "aadhaar",
        re.compile(r"(?<!\d)[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}(?!\d)", re.ASCII),
        lambda s: verhoeff_ok(_digits(s)),
    ),
    ("pan", re.compile(r"\b[A-Z]{3}[ABCFGHJLPT][A-Z]\d{4}[A-Z]\b", re.I | re.ASCII), None),
    (
        "phone",
        re.compile(
            r"(?<![\d+])(?:\+?91[ -]?|0)?[6-9]"
            r"(?:\d{9}|\d{4}[ -]\d{5}|\d{2}[ -]\d{3}[ -]\d{4})(?!\d)"
            # Any country, if its code is there, and the way it's written in North America.
            r"|(?<![\w+])\+[1-9]\d{0,2}(?:[ .-]?\(?\d{1,4}\)?){2,5}(?![\d-])"
            r"|(?<![\w.+-])(?:1[ .-])?(?:\([2-9]\d\d\) ?|[2-9]\d\d[.-])[2-9]\d\d[.-]\d{4}(?![\w-])",
            re.ASCII,
        ),
        lambda s: not s.startswith("+") or 8 <= len(_digits(s)) <= 15,
    ),
    ("otp", _OTP, None),
]


def iban_ok(text: str) -> bool:
    code = text.replace(" ", "")
    if not 15 <= len(code) <= 34:
        return False
    return int("".join(str(int(c, 36)) for c in code[4:] + code[:4])) % 97 == 1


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
    used = bytearray(len(plain))
    for kind, pattern, valid in _PATTERNS:
        if kind == "secret" and kind not in kinds:
            continue
        for m in pattern.finditer(plain):
            if valid and not valid(m.group()):
                continue
            # The group that matched last holds the value, unless it is the quote after it.
            start, end = m.span("quoted" if m.lastgroup == "mark" else m.lastgroup or 0)
            if any(used[start:end]):
                continue
            used[start:end] = b"\1" * (end - start)
            taken.append(Match(kind, start, end))
    for kind, start, end in spoken.find(plain) if {"otp", "secret"} & set(kinds) else ():
        if kind in kinds and not any(used[start:end]):
            used[start:end] = b"\1" * (end - start)
            taken.append(Match(kind, start, end))
    return sorted((t for t in taken if t.kind in kinds), key=lambda t: t.start)


@dataclass
class Vault:
    kinds: list[str]
    prefix: str = ""
    values: dict[str, str] = field(default_factory=dict)
    search: Callable = find
    _tokens: dict[tuple[str, str], str] = field(default_factory=dict)

    def mask(self, text: str) -> str:
        out, last = [], 0
        for m in self.search(text, tuple(self.kinds)):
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
        if kind in ("email", "pan", "iban"):
            return value.lower().replace(" ", "")
        digits = _digits(_ascii_digits(value))
        return digits[-10:] if kind == "phone" else digits

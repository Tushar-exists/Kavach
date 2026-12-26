"""Checks that work on any file, line by line: keys, identity numbers, and JavaScript calls."""

import re

from ..pii import Match, find
from .catalogue import MODEL, component

KEYS = {
    "Anthropic key": r"sk-ant-[\w-]{20,}",
    "OpenAI key": r"sk-(?!ant-)(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}",
    "Google key": r"AIza[\w-]{35}",
    "Hugging Face token": r"hf_[A-Za-z0-9]{30,}",
    "Groq key": r"gsk_[A-Za-z0-9]{40,}",
    "AWS access key": r"AKIA[A-Z0-9]{16}",
    "GitHub token": r"(?:ghp_[A-Za-z0-9]{36}|github_pat_\w{60,})",
}
_KEYS = {name: re.compile(rf"(?<![\w-]){pattern}") for name, pattern in KEYS.items()}
_FAKE = re.compile(r"x{4}|\.{3}|your|example|placeholder|dummy|1234567890abcdef", re.I)
IDENTITY = {"aadhaar": "Aadhaar number", "pan": "PAN", "card": "Payment card number"}

_CARD = re.compile(
    r"(?:4\d{3}|5[1-5]\d\d|6\d{3}|3[47]\d\d)[ -]?(?:\d{4}[ -]?\d{4}[ -]?\d{4}|\d{6}[ -]?\d{5})$"
)
_AADHAAR_LABEL = re.compile(r"aadhaa?r|uidai|आधार", re.I)

_JS_IMPORT = re.compile(r"""(?:from|require\(|import)\s*["']([^"']+)["']""")
_JS_MODEL = re.compile(r"""\bmodel\w*["']?\s*[:=(]\s*["'`]([\w./:-]+)["'`]""", re.I)
_CONFIG_MODEL = re.compile(r"""model\w*["']?\s*[:=]\s*["']?([\w./:-]+)["']?\s*,?\s*$""", re.I)
_JS_CLIENT = re.compile(r"new\s+(OpenAI|Anthropic|Groq|GoogleGenerativeAI|GoogleGenAI)\s*\(")
_JS_EXEC = re.compile(r"\beval\s*\(\s*(?:completion|response|reply|answer|result)\b")

Hit = tuple[str, int, str]


def secrets(text: str) -> list[Hit]:
    return [
        ("KV-SCAN-02", number, f"{name} ending in {match.group()[-4:]}")
        for number, line in enumerate(text.splitlines(), 1)
        for name, pattern in _KEYS.items()
        for match in pattern.finditer(line)
        if not _FAKE.search(match.group())
    ]


def identities(text: str) -> list[Hit]:
    return [
        ("KV-SCAN-10", number, IDENTITY[match.kind])
        for number, line in enumerate(text.splitlines(), 1)
        if len(line) < 5000
        for match in find(line, IDENTITY)
        if _looks_real(line, match)
    ]


def _looks_real(line: str, match: Match) -> bool:
    """Code is full of long numbers: hashes, timestamps, decimals. One in ten passes a checksum."""
    around = line[max(0, match.start - 1) : match.start] + line[match.end : match.end + 1]
    if re.search(r"[\w.-]", around):
        return False
    value = line[match.start : match.end]
    if match.kind == "card":
        return bool(_CARD.match(value))
    if match.kind == "aadhaar":
        return " " in value or bool(_AADHAAR_LABEL.search(line))
    return value.isupper()


def config_models(text: str) -> list[tuple[str, int]]:
    return [
        (match.group(1), number)
        for number, line in enumerate(text.splitlines(), 1)
        if (match := _CONFIG_MODEL.search(line)) and MODEL.match(match.group(1))
    ]


_JS_TOOL = re.compile(
    # Vercel AI SDK and LangChain, then an OpenAI schema, then an MCP server
    r"""(?:\b([\w$]+)\s*:\s*|\bconst\s+([\w$]+)\s*=\s*)(?:tool|createTool)\s*\("""
    r"""|\bfunction\s*:\s*\{\s*name\s*:\s*["'`]([\w-]+)["'`]"""
    r"""|\.(?:registerTool|tool)\(\s*["'`]([\w-]+)["'`]"""
)


class JavaScriptFile:
    # shortcut: reads line by line instead of parsing, so it can't follow values between lines
    def __init__(self, text: str):
        self.hits: list[Hit] = []
        self.models: list[tuple[str, int]] = []
        self.components: list[tuple[str, str, int]] = []
        # The arguments are left out: without a parser they can't be read reliably.
        self.tools = [
            (next(filter(None, match.groups())), text.count("\n", 0, match.start()) + 1, ())
            for match in _JS_TOOL.finditer(text)
        ]
        lines = text.splitlines()
        for number, line in enumerate(lines, 1):
            if line.lstrip().startswith(("//", "*")):
                continue
            for module in _JS_IMPORT.findall(line):
                if found := component(module, python=False):
                    self.components.append((*found, number))
            self.models += [(m, number) for m in _JS_MODEL.findall(line) if MODEL.match(m)]
            if match := _JS_CLIENT.search(line):
                options = "\n".join(lines[number - 1 : number + 5]).split(")", 1)[0]
                if "baseURL" not in options:
                    detail = f"new {match.group(1)}() talks to the provider directly"
                    self.hits.append(("KV-SCAN-03", number, detail))
            if _JS_EXEC.search(line):
                self.hits.append(("KV-SCAN-05", number, "Model output reaches eval()"))

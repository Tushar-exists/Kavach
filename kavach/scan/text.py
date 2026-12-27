"""Checks that work on any file, line by line: keys, identity numbers, and JavaScript calls."""

import re

from ..pii import SECRETS, Match, find
from .catalogue import MODEL, component

_KEYS = {name: re.compile(rf"(?<![\w-]){pattern}") for name, pattern in SECRETS.items()}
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


_JS_HTML = re.compile(
    r"(?:dangerouslySetInnerHTML|\.innerHTML\s*\+?=|\bv-html\s*=|\{@html)"
    r".{0,200}\b(?:completion|response|reply|answer|message|msg|content|output)\b",
    re.I,
)
_CLEANED = re.compile(r"saniti[sz]e|purify|escape", re.I)
_JS_OUTSIDE = re.compile(
    r"\b(?:eval|new Function|exec(?:Sync)?|query)\s*\("
    r".{0,200}\breq(?:uest)?\.(?:body|query|params)\b"
)
_JS_TOKEN = re.compile(r"""algorithms\s*:\s*\[[^\]]*["']none["']""", re.I)
_NO_FILTER = re.compile(r"""[.]BLOCK_NONE\b|["']BLOCK_NONE["']""")
_TRACED = re.compile(
    r"""\bLANG(?:CHAIN_TRACING(?:_V2)?|SMITH_TRACING)["'\]]*\s*[:=]\s*["']?true\b""", re.I
)
_CAPTURED = re.compile(r"CAPTURE_MESSAGE_CONTENT\W+true\b", re.I)
_UNGUARDED = re.compile(
    r"""\b\w*(?:MODERATION|GUARDRAILS?|CONTENT_FILTER)\w*\s*[:=]\s*["']?(?:false|off|disabled|0)\b""",
    re.I,
)
# Vector stores, model servers, notebooks and experiment trackers. Few of them ask for a login.
_OPEN_PORT = re.compile(
    r"""^\s*-\s*["']?(?:0\.0\.0\.0:)?\d+:(6333|11434|8888|5000|19530|8265)["']?\s*$"""
)
_AI_PORTS = {
    "6333": "Qdrant",
    "11434": "Ollama",
    "8888": "Jupyter",
    "5000": "MLflow",
    "19530": "Milvus",
    "8265": "Ray",
}
_INDEX = re.compile(r"--extra-index-url|--trusted-host|index-url[ =]+http://|registry[ =]+http://")
_NOTEBOOK = re.compile(r"--(?:NotebookApp|ServerApp|IdentityProvider)\.token=(?:''|\"\"|\s|$)")
_INSTALLS = re.compile(
    r"(?:^|/)(?:requirements[^/]*\.txt|Dockerfile[^/]*|pip\.conf)$|\.(?:sh|ya?ml)$"
)


def settings(path: str, text: str) -> list[Hit]:
    """Switches that look the same in code and in settings files."""
    if path.endswith((".md", ".csv")):
        return []
    hits = []
    for number, line in enumerate(text.splitlines(), 1):
        if len(line) > 5000 or line.lstrip().startswith(("#", "//", "*")):
            continue
        if _NO_FILTER.search(line):
            hits.append(("KV-SCAN-22", number, "BLOCK_NONE lets every reply through"))
        if _UNGUARDED.search(line):
            hits.append(("KV-SCAN-22", number, "A guardrail is switched off"))
        if (port := _OPEN_PORT.match(line)) and _AI_PORTS[port[1]].lower() in text.lower():
            name = _AI_PORTS[port[1]]
            hits.append(("KV-SCAN-20", number, f"{name} can be reached from other computers"))
        if _TRACED.search(line) or _CAPTURED.search(line):
            hits.append(("KV-SCAN-09", number, "Tracing keeps a copy of every prompt and reply"))
        if _NOTEBOOK.search(line):
            hits.append(("KV-SCAN-20", number, "The notebook opens without a password"))
        if _INSTALLS.search(path) and (match := _INDEX.search(line)):
            hits.append(("KV-SCAN-23", number, f"{match.group().split()[0]} is used"))
    return hits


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
            if _JS_HTML.search(line) and not _CLEANED.search(line):
                self.hits.append(("KV-SCAN-18", number, "Model output may be shown as raw HTML"))
            if _JS_TOKEN.search(line):
                self.hits.append(("KV-SCAN-21", number, "Tokens without a signature are accepted"))
            if _JS_OUTSIDE.search(line):
                self.hits.append(("KV-SCAN-17", number, "Text from a request is run"))
            if _JS_EXEC.search(line):
                self.hits.append(("KV-SCAN-05", number, "Model output reaches eval()"))

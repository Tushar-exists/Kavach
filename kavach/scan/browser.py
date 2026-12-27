"""What a web page gives away: open tables, open Firebase rules and secret keys.

Apps that an AI wrote often talk to their database straight from the page. That is only safe when
the database itself checks who is asking.
"""

import re
from collections.abc import Iterator

_WEB_DATABASE = re.compile(r"@supabase/|supabase\.co\b|\bcreate_?client\b.*supabase", re.I)
_NAME = r"(?:if\s+not\s+exists\s+)?(?:only\s+)?((?:\"?\w+\"?\.)?\"?\w+\"?)"
_MAKES = re.compile(rf"\bcreate\s+table\s+{_NAME}", re.I)
_DROPS = re.compile(r"\bdrop\s+table\s+(?:if\s+exists\s+)?((?:\"?\w+\"?\.)?\"?\w+\"?)", re.I)
_LOCKS = re.compile(
    r"\balter\s+table\s+(?:if\s+exists\s+)?(?:only\s+)?((?:\"?\w+\"?\.)?\"?\w+\"?)\s+"
    r"(?:force|enable)\s+row\s+level\s+security",
    re.I,
)
_LOCKS_ALL = re.compile(r"\bexecute\b[^;]*enable\s+row\s+level\s+security", re.I)
_POLICY = re.compile(r"\bcreate\s+policy\b[^;]*;", re.I)
_OPEN = re.compile(r"\b(?:using|with\s+check)\s*\(\s*(?:true|1\s*=\s*1)\s*\)", re.I)
_LIMITED = re.compile(r"\bto\s+(?:service_role|postgres|supabase_admin)\b", re.I)
_READS = re.compile(r"\bfor\s+select\b", re.I)
_PUBLIC_KEY = re.compile(
    r"\b((?:NEXT_PUBLIC|VITE|REACT_APP|EXPO_PUBLIC|PUBLIC|NUXT_PUBLIC|GATSBY)_\w*"
    r"(?:SERVICE_ROLE|SECRET|PRIVATE_KEY"
    r"|(?:OPENAI|ANTHROPIC|CLAUDE|GEMINI|GROQ|OPENROUTER)\w*(?:KEY|TOKEN))\w*)\b"
)
_NOT_SECRET = re.compile(
    r"_(?:URL|MODEL|HOST|ENDPOINT|ENABLED|NAME|ID|REGION|VERSION)$|PUBLISHABLE"
)
_IN_PAGE = re.compile(r"\bdangerouslyAllowBrowser\s*:\s*true")
_PAGES = (".js", ".jsx", ".ts", ".tsx", ".mjs")
_FIREBASE_OPEN = re.compile(r"\ballow\s+([\w,\s]+?)\s*(?::\s*if\s+true\s*)?;")

Found = tuple[str, tuple[str, int, str]]


def _bare(name: str) -> str:
    name = name.replace('"', "").lower()
    return name.removeprefix("public.")


def _line(text: str, at: int) -> int:
    return text.count("\n", 0, at) + 1


def _code(sql: str) -> str:
    """Comments blanked out, with every line where it was."""
    return re.sub(
        r"--[^\n]*|/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group()), sql, flags=re.S
    )


def check(files: dict[str, str]) -> Iterator[Found]:
    for path, text in files.items():
        if path.endswith(".rules"):
            code = re.sub(r"//[^\n]*", "", text)
            for hit in _FIREBASE_OPEN.finditer(code):
                may = " ".join(hit[1].split())
                if not set(re.findall(r"\w+", may)) <= {"read", "get", "list"}:
                    yield path, ("KV-SCAN-50", _line(code, hit.start()), f"Everyone may {may}")
        elif not path.endswith((".md", ".sql", ".example", ".sample")):
            for number, line in enumerate(text.splitlines(), 1):
                if (key := _PUBLIC_KEY.search(line)) and not _NOT_SECRET.search(key[1]):
                    yield path, ("KV-SCAN-51", number, f"{key[1]} ends up in the web page")
                elif _IN_PAGE.search(line):
                    yield path, ("KV-SCAN-51", number, "The AI key is used inside the web page")
    from_page = any(_WEB_DATABASE.search(t) for p, t in files.items() if p.endswith(_PAGES))
    if from_page or any(path.startswith("supabase/") for path in files):
        yield from _tables({p: _code(t) for p, t in files.items() if p.endswith(".sql")})


def _tables(files: dict[str, str]) -> Iterator[Found]:
    everything = "\n".join(files.values())
    safe = {_bare(name) for name in _LOCKS.findall(everything) + _DROPS.findall(everything)}
    seen = set()
    for path, text in files.items():
        for hit in _MAKES.finditer(text):
            name = _bare(hit[1])
            # Only the public schema can be reached from a page, unless someone opened another.
            if "." in name or name in safe or name in seen or _LOCKS_ALL.search(everything):
                continue
            seen.add(name)
            detail = f"The table {name} has no row level security"
            yield path, ("KV-SCAN-50", _line(text, hit.start()), detail)
        for hit in _POLICY.finditer(text):
            if _OPEN.search(hit[0]) and not _LIMITED.search(hit[0]) and not _READS.search(hit[0]):
                detail = "This policy lets everyone change the data"
                yield path, ("KV-SCAN-50", _line(text, hit.start()), detail)

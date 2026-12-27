import hashlib
import json
import os
from pathlib import Path

SKIP = {".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__", "vendor", "site"}
CODE = {".py", ".ipynb", ".js", ".jsx", ".ts", ".tsx", ".mjs"}
CONFIG = {".yaml", ".yml", ".toml", ".json", ".env", ".ini", ".cfg", ".csv", ".txt", ".sh", ".md"}
CONFIG |= {".mdc", ".tf", ".sql", ".rules"}
RULES_FILES = (".cursorrules", ".windsurfrules", ".clinerules")
PICKLED = (".pkl", ".pickle", ".joblib", ".dill")  # noted by name, never opened
MAX_BYTES = 400_000


def wanted(path: str) -> bool:
    parts = path.split("/")
    name = parts[-1]
    if SKIP & set(parts[:-1]) or name.endswith((".min.js", "-lock.json", ".lock")):
        return False
    return (
        name.startswith((".env", "Dockerfile", *RULES_FILES)) or Path(name).suffix in CODE | CONFIG
    )


def read_project(root: str | Path) -> dict[str, str]:
    root = Path(root)
    files = {}
    paths = []
    for folder, inner, names in os.walk(root):
        inner[:] = [name for name in inner if name not in SKIP]
        paths += [Path(folder, name) for name in names]
    # By parts, because Windows would sort without regard to case.
    for path in sorted(paths, key=lambda p: p.parts):
        name = path.relative_to(root).as_posix()
        if name.endswith(PICKLED) and not SKIP & set(name.split("/")[:-1]):
            files[name] = ""
        elif name.endswith(".sha256") and path.is_file():
            files[name] = _fingerprint(path)
        elif wanted(name) and path.is_file() and path.stat().st_size <= MAX_BYTES:
            files[name] = path.read_text(encoding="utf-8", errors="ignore")
    return files


def _fingerprint(path: Path) -> str:
    """Whether a file still matches the SHA-256 written next to it."""
    target = path.with_suffix("")
    expected = path.read_text("utf-8", "ignore").split()[:1]
    if not expected or not target.is_file():
        return ""
    with target.open("rb") as data:
        real = hashlib.file_digest(data, "sha256").hexdigest()
    return "same" if real == expected[0].lower() else "different"


def notebook_code(text: str) -> str:
    """Code cells joined together. Shell and magic lines are blanked so the rest still parses."""
    try:
        cells = json.loads(text).get("cells", [])
    except (json.JSONDecodeError, AttributeError, RecursionError):
        return ""
    lines = [
        line
        for cell in cells
        if cell.get("cell_type") == "code"
        for line in "".join(cell.get("source", [])).splitlines()
    ]
    return "\n".join("pass" if line.lstrip().startswith(("!", "%")) else line for line in lines)

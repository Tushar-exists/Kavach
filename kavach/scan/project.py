import json
import os
from pathlib import Path

SKIP = {".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__", "vendor", "site"}
CODE = {".py", ".ipynb", ".js", ".jsx", ".ts", ".tsx", ".mjs"}
CONFIG = {".yaml", ".yml", ".toml", ".json", ".env", ".ini", ".cfg", ".csv", ".txt", ".sh", ".md"}
MAX_BYTES = 400_000


def wanted(path: str) -> bool:
    parts = path.split("/")
    name = parts[-1]
    if SKIP & set(parts[:-1]) or name.endswith((".min.js", "-lock.json", ".lock")):
        return False
    return name.startswith((".env", "Dockerfile")) or Path(name).suffix in CODE | CONFIG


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
        if wanted(name) and path.is_file() and path.stat().st_size <= MAX_BYTES:
            files[name] = path.read_text(encoding="utf-8", errors="ignore")
    return files


def notebook_code(text: str) -> str:
    """Code cells joined together. Shell and magic lines are blanked so the rest still parses."""
    try:
        cells = json.loads(text).get("cells", [])
    except (json.JSONDecodeError, AttributeError):
        return ""
    lines = [
        line
        for cell in cells
        if cell.get("cell_type") == "code"
        for line in "".join(cell.get("source", [])).splitlines()
    ]
    return "\n".join("pass" if line.lstrip().startswith(("!", "%")) else line for line in lines)

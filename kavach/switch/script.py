"""Your app: the script that starts it goes through `kavach run`."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from .. import launch
from ..files import read_json

SPARE = ":unguarded"
STARTERS = (
    ("manage.py", r"django", ["python", "manage.py", "runserver"]),
    ("*.py", r"^\s*(?:import|from)\s+streamlit\b", ["streamlit", "run", "{file}"]),
    ("*.py", r"^(\w+)\s*(?::\s*\w+\s*)?=\s*FastAPI\(", ["uvicorn", "{module}:{found}", "--reload"]),
    ("*.py", r"\.launch\(|\.run\(|__name__\s*==", ["python", "{file}"]),
)
FIRST = ("app.py", "main.py", "server.py", "bot.py", "agent.py")


def python_word() -> str:
    """How a script can call Kavach. The usual word, so that the line means the same elsewhere."""
    for name in ("python", "python3"):
        if program := shutil.which(name):
            asked = [program, "-c", "import kavach"]
            if subprocess.run(asked, capture_output=True, cwd=Path.home()).returncode == 0:
                return name
    # Windows takes the quotes off a line that starts with one, and then can't find the program.
    call = "call " if os.name == "nt" else ""
    return f'{call}"{sys.executable}"'.replace("\\", "/")


def _scripts(folder: Path) -> dict[str, str]:
    scripts = read_json(folder / "package.json").get("scripts")
    return scripts if isinstance(scripts, dict) else {}


def script_of(folder: Path) -> str:
    """The script that starts the app while someone works on it. Never `start`: hosts run that."""
    return "dev" if isinstance(_scripts(folder).get("dev"), str) else ""


def covers(finding, files: dict[str, str]) -> bool:
    """Whether a call that the scanner sees going straight to a provider really goes to Kavach."""
    if finding.rule != "KV-SCAN-03" or not finding.line:
        return False
    line = files[finding.path].splitlines()[finding.line - 1]
    return not launch.ELSEWHERE.search(line)


def runner_of(folder: Path) -> str:
    for lock, name in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lock", "bun")):
        if (folder / lock).exists():
            return name
    return "npm"


def _swap(folder: Path, old: str, new: str) -> None:
    """Changes one place and leaves the rest of the file as its owner wrote it."""
    file = folder / "package.json"
    with file.open(encoding="utf-8", newline="") as opened:
        text = opened.read()
    if text.count(old) != 1:
        raise SystemExit("Kavach can't tell where to change package.json, so it left it alone.")
    text = text.replace(old, new)
    json.loads(text)
    with file.open("w", encoding="utf-8", newline="") as opened:
        opened.write(text)


def _line(folder: Path, name: str) -> tuple[str, str, str]:
    """A script as it stands in the file: all of it, the space before it, and its command."""
    with (folder / "package.json").open(encoding="utf-8", newline="") as opened:
        text = opened.read()
    start = re.search(r'"scripts"\s*:\s*\{', text)
    pattern = rf'(\s*)"{re.escape(name)}"\s*:\s*("(?:[^"\\]|\\.)*")'
    found = re.compile(pattern).search(text, start.end()) if start else None
    if not found:
        raise SystemExit("Kavach can't read the scripts in package.json, so it left it alone.")
    return found[0], found[1], found[2]


def has_spare(folder: Path) -> bool:
    """Whether its script was changed."""
    return any(name.endswith(SPARE) for name in _scripts(folder))


def on(folder: Path) -> None:
    name = script_of(folder)
    line, space, command = _line(folder, name)
    runner = runner_of(folder)
    last = " --" if runner == "npm" else ""  # so that what you add to the command still arrives
    ours = json.dumps(f"{python_word()} -m kavach run {runner} run {name}{SPARE}{last}")
    _swap(folder, line, f'{space}"{name}": {ours},{space or " "}"{name}{SPARE}": {command}')


def off(folder: Path) -> bool:
    spare = next((name for name in _scripts(folder) if name.endswith(SPARE)), "")
    if not spare:
        return False
    name = spare.removesuffix(SPARE)
    line, _, command = _line(folder, spare)
    guarded, space, _ = _line(folder, name) if name in _scripts(folder) else ("", "", "")
    if " -m kavach run " in guarded:
        _swap(folder, f"{guarded},{line}", f'{space}"{name}": {command}')
    return True


def starter_of(folder: Path) -> list[str]:
    """What usually starts this Python app."""
    for pattern, says, command in STARTERS:
        files = sorted(folder.glob(pattern), key=lambda f: (f.name not in FIRST, f.name))
        for file in files:
            hit = re.search(says, file.read_text("utf-8", errors="ignore"), re.M)
            if hit:
                found = hit[1] if hit.re.groups else ""
                words = {"file": file.name, "module": file.stem, "found": found}
                return [part.format(**words) for part in command]
    return []

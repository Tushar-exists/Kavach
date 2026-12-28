"""Keeps a copy of a project before a step that can't be taken back, and puts it back on request.

It copies the project's own files. What a command does to a database on another computer, or to a
message that was sent, can't be undone here, and the window says so.
"""

import json
import os
import re
import secrets
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from .scan.project import SKIP

MOST_BYTES, MOST_FILES, COPIES = 200_000_000, 20_000, 10
_ID = re.compile(r"\d{8}T\d{12}-[0-9a-f]{6}")
_MADE_AGAIN = (SKIP | {".next", "target", "coverage", ".cache", ".turbo"}) - {
    ".git",
    "site",
    "vendor",
}


def _files(folder: Path) -> list[Path] | None:
    """None if there is too much to copy while somebody waits."""
    found, size = [], 0
    for place, inner, names in os.walk(folder):
        inner[:] = [n for n in inner if n not in _MADE_AGAIN and not Path(place, n).is_symlink()]
        for name in names:
            file = Path(place, name)
            if file.is_symlink() or not file.is_file():
                continue
            inside = file.relative_to(folder)
            # Git's locks are gone in a moment. One that came back would stop git from working.
            if inside.parts[0] == ".git" and name.endswith(".lock"):
                continue
            try:
                size += file.stat().st_size
            except FileNotFoundError:
                continue
            found.append(inside)
            if size > MOST_BYTES or len(found) > MOST_FILES:
                return None
    return found


def _git(folder: Path, *words: str) -> str:
    try:
        done = subprocess.run(
            ["git", "-C", str(folder), *words], capture_output=True, text=True, timeout=10
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def keep(home: Path, folder: Path, spare: str = "") -> tuple[str, int]:
    """The copy's id and how many files it has. No id means that there is no copy."""
    try:
        if not folder.is_absolute() or folder == Path.home() or folder == Path(folder.anchor):
            return "", 0
        files = _files(folder)
        if not files:
            return "", 0
        made = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f") + f"-{secrets.token_hex(3)}"
        place = home / "undo" / made
        count = 0
        for file in files:
            copy = place / "files" / file
            copy.parent.mkdir(parents=True, exist_ok=True)
            try:
                shutil.copy2(folder / file, copy)
            except FileNotFoundError:  # git tidies up by itself, also while this runs
                continue
            count += 1
        # Written last, so half a copy never looks like a whole one.
        told = {"folder": str(folder), "commit": _git(folder, "rev-parse", "HEAD")}
        (place / "copy.json").write_text(json.dumps(told), encoding="utf-8")
    except OSError:
        return "", 0
    for old in sorted(p for p in place.parent.iterdir() if _ID.fullmatch(p.name))[:-COPIES]:
        if old.name == spare:
            continue
        shutil.rmtree(old, ignore_errors=True)
    return made, count


def back(home: Path, made: str) -> tuple[int, str, str]:
    """Returns how many files came back, the copy of how it was just now, and a branch, if any."""
    place = home / "undo" / made
    if not _ID.fullmatch(made) or not (place / "copy.json").is_file():
        raise ValueError("That copy is gone. Kavach keeps the last ten.")
    told = json.loads((place / "copy.json").read_text("utf-8"))
    folder, count, before = Path(told["folder"]), 0, ""
    if folder.exists():
        before, _ = keep(home, folder, spare=made)
    has_git = (folder / ".git").exists()
    for copy in (place / "files").rglob("*"):
        file = copy.relative_to(place / "files")
        if not copy.is_file() or (has_git and file.parts[0] == ".git"):
            continue
        now = folder / file
        if now.is_file() and now.read_bytes() == copy.read_bytes():
            continue
        now.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(copy, now)
        count += 1
    commit, branch = told.get("commit", ""), ""
    # Commits that a reset threw away are still there. A branch makes them easy to find.
    if has_git and commit and commit != _git(folder, "rev-parse", "HEAD"):
        branch = f"kavach-{made}"
        if _git(folder, "cat-file", "-t", commit) != "commit":
            branch = ""
        else:
            _git(folder, "branch", branch, commit)
    return count, before, branch

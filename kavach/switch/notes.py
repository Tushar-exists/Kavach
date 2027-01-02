"""Changes in the settings of other programs, kept to this computer and easy to take back."""

import contextlib
from pathlib import Path

from ..files import save_json


def keep_here(folder: Path, file: Path) -> None:
    """The file is about this computer, so it shouldn't reach anybody else's."""
    exclude = folder / ".git/info/exclude"
    if exclude.parent.is_dir():
        listed = exclude.read_text("utf-8") if exclude.exists() else ""
        if file.as_posix() not in listed.splitlines():
            end = "" if not listed or listed.endswith("\n") else "\n"
            exclude.write_text(f"{listed}{end}{file.as_posix()}\n", encoding="utf-8")


def save_or_remove(file: Path, found: dict) -> None:
    if found:
        save_json(file, found)
        return
    file.unlink()
    with contextlib.suppress(OSError):  # only when nothing else is in there
        file.parent.rmdir()

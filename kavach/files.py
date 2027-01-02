"""Reads and writes the small JSON files that Kavach and other programs keep."""

import json
from pathlib import Path


def read_json(file: Path) -> dict:
    """What a file holds, or nothing if it isn't there or can't be read."""
    try:
        found = json.loads(file.read_text("utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def save_json(file: Path, found: dict) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(found, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

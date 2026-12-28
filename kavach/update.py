"""`kavach update`: looks for a newer Kavach, and only when someone asks."""

import json
import re
import subprocess
import sys
import urllib.request

from . import VERSION, launch

SITE = "https://tushar-exists.github.io/Kavach"


def newest() -> str:
    with urllib.request.urlopen(f"{SITE}/version.json", timeout=15) as answer:
        said = str(json.loads(answer.read())["version"])
    if not re.fullmatch(r"\d+\.\d+\.\d+", said):  # it becomes part of an address
        raise ValueError(said)
    return said


def _number(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def main(args=None) -> int:
    try:
        there = newest()
    except (OSError, ValueError, KeyError, TypeError):
        print("Kavach couldn't look for a new version. Try again later.")
        return 1
    if _number(there) <= _number(VERSION):
        print(f"You have the newest Kavach, {VERSION}.")
        return 0
    print(f"Getting Kavach {there}. You have {VERSION}.", flush=True)
    launch.stop()
    wheel = f"{SITE}/kavach-{there}-py3-none-any.whl"
    done = subprocess.call([sys.executable, "-m", "pip", "install", "--quiet", "--upgrade", wheel])
    if done == 0:
        print("Done. It starts again by itself when an agent or your app needs it.")
    return done

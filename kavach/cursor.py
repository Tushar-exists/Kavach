"""What Cursor runs before each step: it asks Kavach, and Cursor waits for the answer.

This starts for every command, so it loads nothing but Python's own parts. If anything goes wrong
the answer is no: a guard that fails quietly is worse than none.
"""

import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

ADDRESS = f"http://127.0.0.1:{os.environ.get('KAVACH_PORT', '8787')}/api/step"
OFF = "Kavach isn't answering, so nothing runs. Start it with: python -m kavach"


def _read(raw: bytes) -> dict:
    # PowerShell hands the text over in its own ways.
    wide = raw[:2] in (b"\xff\xfe", b"\xfe\xff")
    asked = json.loads(raw.decode("utf-16" if wide else "utf-8-sig", "replace"))
    if not isinstance(asked, dict):
        raise ValueError("not a step")
    return asked


def _ask(asked: dict) -> dict:
    body = json.dumps(asked).encode()
    request = urllib.request.Request(ADDRESS, body, {"content-type": "application/json"})
    with urllib.request.urlopen(request, timeout=280) as answer:
        return json.loads(answer.read())


def answer(raw: bytes) -> dict:
    try:
        asked = _read(raw)
    except ValueError:
        return no("Kavach couldn't read this step, so it didn't run.")
    for again in (False, True):
        try:
            return _ask(asked)
        except urllib.error.HTTPError as error:
            return no(f"{OFF} (It said {error.code}.)")
        except (OSError, ValueError):
            if again:
                break
            starter = [sys.executable, "-P", "-m", "kavach", "up"]
            quiet = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL}
            subprocess.run(starter, stderr=subprocess.DEVNULL, **quiet)
    return no(OFF)


def no(why: str) -> dict:
    return {"permission": "deny", "user_message": why, "agent_message": why}


def main() -> int:
    print(json.dumps(answer(sys.stdin.buffer.read())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

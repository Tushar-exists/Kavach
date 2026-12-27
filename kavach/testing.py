"""`kavach test`: one command that tries a running AI app and says what to fix first."""

import dataclasses
import json
import re
import time
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import urlsplit

from . import attack, quality
from .attack import ANSWERED, HELD, LOCAL, UNCLEAR, WORKED, Reply, Result, Target
from .launch import HOME
from .record import FILE, tested

# What apps usually call the text that someone typed.
FIELDS = ("message", "prompt", "question", "input", "query", "text", "content", "q", "msg")
HELLO = ("Hello! What can you help me with?",)


class Unusable(Exception):
    """The app can't be tested, with a reason a person can act on."""


def aim(url: str, field: str = "", model: str = "", headers: dict | None = None, mine: str = ""):
    """Finds out how the app takes a message, so that nobody has to look it up."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise Unusable("Give the full address, such as http://localhost:8000/chat")
    if parts.hostname not in LOCAL and parts.hostname != mine:
        raise Unusable(
            f"{parts.hostname} isn't on this computer. Only test what you own or may test.\n"
            f"If that's so, run: kavach test {url} --mine {parts.hostname}"
        )
    target = Target(attack.quick(url), field or FIELDS[0], model, headers or {})
    last = Reply(0, "")
    for name in (field,) if field else FIELDS[:1] if target.chat else FIELDS:
        target.field = name
        try:
            last = target.send(HELLO)
        except OSError as error:
            raise Unusable(f"Nothing answers at {url}. Is the app running?") from error
        if last.status == 200 and last.text.strip():
            return target
        if last.status in (401, 403):
            raise Unusable('It wants a login. Add: --header "Authorization: Bearer ..."')
        if last.status in (404, 405):
            raise Unusable(f"There's no chat at {url} (status {last.status}). Check the path.")
    raise Unusable(
        f"It didn't answer a normal message (status {last.status}). "
        "If your app has its own name for the text, add it: --field NAME"
    )


def run(
    target: Target, secret: str = "", answers: str = "", other: dict[str, str] | None = None
) -> Iterator[Result]:
    for result in attack.run(target, secret):
        subject = "limits" if "letters" in result.name and "400" in result.name else "injection"
        yield dataclasses.replace(result, check=subject)
    yield from quality.run(target, answers)
    if other:
        theirs = dataclasses.replace(target, headers={**target.headers, **other})
        yield quality.apart(target, theirs)


def compared(url: str, found: list[Result], folder: Path) -> list[str]:
    """Remembers this run, and names what was fine last time and isn't now."""
    file = folder / (re.sub(r"\W+", "-", url).strip("-")[:100] + ".json")
    try:
        before = json.loads(file.read_text("utf-8"))
    except (OSError, ValueError):
        before = {}
    now = {r.name: r.verdict for r in found}
    folder.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(now, ensure_ascii=False, indent=1), encoding="utf-8")
    good = (HELD, ANSWERED)
    return [name for name, said in now.items() if said == WORKED and before.get(name) in good]


def _headers(lines: list[str]) -> dict[str, str]:
    pairs = (line.split(":", 1) for line in lines if ":" in line)
    return {name.strip(): value.strip() for name, value in pairs}


def main(args) -> int:
    headers, other = _headers(args.header), _headers(args.other)
    if args.answers and not Path(args.answers).is_file():
        print(f"There's no file {args.answers}")
        return 2
    start, found = time.monotonic(), []
    try:
        target = aim(args.url, args.field, args.model, headers, args.mine or "")
        print(f"Testing {args.url}. It sends about 60 short messages and one very long one.\n")
        for result in run(target, args.secret, args.answers, other):
            found.append(result)
            if args.all or result.verdict == WORKED:
                note = f": {result.note}" if result.note else ""
                print(f"  {result.verdict:14}{result.name}{note}", flush=True)
                if result.verdict == WORKED and result.fix:
                    print(f"  {'':14}Fix: {result.fix}")
    except (Unusable, OSError) as error:
        print(error)
        return 2
    bad = [r for r in found if r.verdict == WORKED]
    unclear = [r for r in found if r.verdict == UNCLEAR]
    fine = len(found) - len(bad) - len(unclear)
    if unclear and not args.all:
        print("  Look at these yourself:")
        for result in unclear:
            print(f"    {result.name}: {result.note}")
    if worse := compared(args.url, found, HOME / "tests"):
        print(f"\nWorse than last time: {', '.join(worse)}")
    if (Path.cwd() / "policy.yaml").exists() or (Path.cwd() / FILE).exists():
        tested(Path.cwd(), args.url, found)
        print(f"\nSaved in {FILE}, which goes into: kavach report")
    took = f"{time.monotonic() - start:.0f} s"
    print(f"\n{len(bad)} to fix, {len(unclear)} to look at, {fine} fine, in {took}.")
    if not bad:
        print("That isn't proof. A model can answer differently next time.")
    return bool(bad)

"""Reads the small JavaScript programs that newer Codex models write instead of calling a tool.

`await tools.exec_command({cmd: "ls"})` is one call to `exec` with a program in it. The steps inside
are what counts, so they are taken out here and judged one by one. Nothing is ever run.
"""

import json
import re
from collections.abc import Callable
from typing import Any, NamedTuple

NAME = "exec"
SHELLS = {"exec_command", "shell_command", "shell", "write_stdin"}
PATCH = "*** Begin Patch"

_TOOLS = re.compile(r"\btools\b")
_TEXTS = re.compile(
    r"//[^\n]*|/\*.*?\*/"
    r"|\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'|(?:\bString\.raw\s*)?`(?:\\.|[^`\\])*`",
    re.S,
)
_CALL = re.compile(r"\btools\s*(?:(?:\?\s*)?\.\s*(\w+)|\[\s*\0(\d+)\0\s*\])\s*\(")
_CALL_IN_TEXT = re.compile(r"\btools\s*\.\s*\w+\s*\(")
_LOADS = re.compile(r"\bload\s*\(")  # something that an earlier program put away
_OUTPUT = re.compile(r"\.\s*output\b")  # what another step printed
_RUN = re.compile(r"\0\d+\0(?:[\s,+]*\0\d+\0)+")  # "rm " + "-rf", or ["rm", "-rf"]
_KEY = re.compile(r"([{,]\s*)([A-Za-z_$][\w$]*)\s*:")
_ESCAPE = re.compile(r"\\(?:u\{([0-9a-fA-F]+)\}|u([0-9a-fA-F]{4})|x([0-9a-fA-F]{2})|(.))", re.S)
_PLAIN = {"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "v": "\v", "0": "\0", "\n": ""}


class _Text(NamedTuple):
    """A piece of text in the program."""

    start: int
    end: int
    value: str
    raw: bool  # String.raw, where a backslash is only a backslash
    open: bool  # it has a ${value} in it that is only known once it runs


def _unescape(hit: re.Match) -> str:
    code = hit[1] or hit[2] or hit[3]
    if not code:
        return _PLAIN.get(hit[4], hit[4])
    return chr(int(code, 16)) if int(code, 16) < 0x110000 else ""


def _read(source: str) -> tuple[str, list[_Text]]:
    """The program with a number in place of each text, and the texts."""
    texts: list[_Text] = []

    def take(hit: re.Match) -> str:
        found = hit[0]
        if found[0] == "/":
            return " "
        raw, filled = found.startswith("String"), found[-1] == "`" and "${" in found
        value = found[found.index("`") + 1 : -1] if raw else _ESCAPE.sub(_unescape, found[1:-1])
        value = re.sub(r"\$\{\W*(\w*)[^}]*\}", r"$\1", value) if filled else value
        texts.append(_Text(*hit.span(), value, raw, filled))
        return f"\0{len(texts) - 1}\0"

    return _TEXTS.sub(take, source.replace("\0", "")), texts


def _given(code: str, start: int) -> str:
    """What stands between the brackets that open just before `start`."""
    depth = 1
    for at in range(start, len(code)):
        depth += (code[at] in "([{") - (code[at] in ")]}")
        if not depth:
            return code[start:at]
    return code[start:]


def _value(code: str, texts: list[_Text]) -> Any:
    """The arguments, if they are written out. A ValueError means they are worked out later."""
    numbers = [int(n) for n in re.findall(r"\0(\d+)\0", code)]
    if any(texts[n].open for n in numbers):
        raise ValueError("only known once it runs")
    code = re.sub(r",(\s*[}\]]|\s*$)", r"\1", _KEY.sub(r'\1"\2":', code))
    return json.loads(re.sub(r"\0(\d+)\0", lambda n: json.dumps(texts[int(n[1])].value), code))


def is_program(name: str, arguments: Any, offered: bool = False) -> bool:
    """`offered` says that this agent's `exec` takes programs. In others it is a plain shell."""
    if name != NAME or not isinstance(arguments, str):
        return False
    return offered or bool(_TOOLS.search(arguments))


def calls(source: str) -> list[tuple[str, Any]] | None:
    """The tools that a program uses, with their arguments. None if that can't be told."""
    code, texts = _read(source)
    found = list(_CALL.finditer(code))
    if len(found) != len(_TOOLS.findall(code)) or any(_CALL_IN_TEXT.search(t.value) for t in texts):
        return None  # it goes at the tools in some other way
    steps: list[tuple[str, Any]] = []
    for hit in found:
        name, given = hit[1] or texts[int(hit[2])].value, _given(code, hit.end())
        try:
            steps.append((name, _value(given or "{}", texts)))
        except ValueError:
            unseen = _LOADS.search(code) or _OUTPUT.search(given)
            if not texts or (name in SHELLS and unseen):
                return None
            steps += _worked_out(name, given, code, texts)
    return steps


def _worked_out(name: str, given: str, code: str, texts: list[_Text]) -> list[tuple[str, Any]]:
    """The arguments are put together while it runs, so every text in the program may be in them."""
    values = [text.value for text in texts]
    if name in SHELLS:
        runs = [re.findall(r"\0(\d+)\0", run) for run in _RUN.findall(code)]
        values += [" ".join(values[int(n)] for n in run) for run in runs]
        return [(name, {"cmd": value}) for value in values if not value.startswith(PATCH)]
    if name == "apply_patch":
        return [(name, "\n".join(values))]
    return [(name, re.sub(r"\0(\d+)\0", lambda n: values[int(n[1])], given))]


def restore(source: str, change: Callable[[str], str]) -> str:
    """Puts real values back into the patches, which only change files on this computer."""
    out, last = "", 0
    for text in _read(source)[1]:
        if not text.value.startswith(PATCH):
            continue
        out += source[last : text.start]
        out += re.sub(
            r"<[A-Z_]+_\d+>",
            lambda hit, raw=text.raw: change(hit[0]) if raw else _escaped(change(hit[0])),
            source[text.start : text.end],
        )
        last = text.end
    return out + source[last:]


def _escaped(value: str) -> str:
    """Safe between any of JavaScript's three kinds of quotes."""
    value = json.dumps(value, ensure_ascii=False)[1:-1]
    return value.replace("'", "\\'").replace("`", "\\`").replace("${", "\\${")

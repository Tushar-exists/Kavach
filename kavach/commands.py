"""What a shell command would do. It is read as a shell would read it, not searched for words.

When it can't tell, as in `rm -rf "$DIR"`, it says there is a risk.
"""

import re
import shlex
from collections.abc import Iterator
from itertools import pairwise, takewhile
from typing import Literal

from .shell import (
    CARRIED_ON,
    CLOUDS,
    DATABASES,
    EVALS,
    FETCH,
    FINDERS,
    KNOWN,
    LANGUAGES,
    LOOKUPS,
    ONLY_COPY,
    POWERSHELL,
    READERS,
    REMOTES,
    REMOVE,
    RUNNERS,
    SHELLS,
    STORES,
    TALKERS,
    Fed,
    Part,
    decoded,
    downloads,
    fetches,
    has_flag,
    name_of,
    outputs_of,
    programs_in,
    result_of,
    tells,
    unquoted,
    unread,
    wipes_rows,
    with_values,
    without_text,
)

Risk = Literal["delete", "download", "send", "git", "data"]
REASONS: dict[str, str] = {
    "delete": "It deletes files that may not come back.",
    "download": "It runs a script from the internet, or one that is hidden.",
    "send": "It sends files or command output to another computer.",
    "git": "It can overwrite or throw away work in git.",
    "data": "It destroys data or running systems.",
}

# Made again by a build or an install, so deleting them loses nothing.
_REBUILT = set(
    "node_modules dist build out target coverage htmlcov venv tmp temp .next .nuxt .output .turbo "
    ".cache .parcel-cache .svelte-kit .vite .nyc_output .venv __pycache__ .pytest_cache "
    ".ruff_cache .mypy_cache .tox .eggs .gradle .ds_store".split()
)
_LEFTOVERS = (".egg-info", ".pyc", ".pyo", ".log", ".tmp", ".tsbuildinfo")

# --- The five risks ------------------------------------------------------------------------------

_TEMP = re.compile(
    r"(?:^/(?:private/)?(?:var/)?tmp|^\$\{?tmpdir(?::-/tmp)?\}?|^\$env:te?mp|^%te?mp%"
    r"|/appdata/local/temp|^/var/folders/[^/]+/[^/]+/t)/[^/*]",
    re.I,
)
_HOME = re.compile(r"~|\$home|\$\{home\}|\$env:userprofile|%userprofile%|[a-z]:")
_EVERY = re.compile(r"(?:.*[\\/])?\*(?:\.\*)?")


def _lost(path: str) -> bool:
    """Whether deleting this could lose something that a build doesn't make again."""
    path = re.sub(r"[\\/]+", "/", path.strip())
    parts = [p for p in path.lower().split("/") if p not in ("", ".")]
    if ".." in parts:
        return True
    if _TEMP.search(path):
        return False
    if len(parts) > 1 and parts[-1] in ("*", "**", "*.*"):
        parts.pop()  # everything in a folder is as good as the folder
    if not parts or (len(parts) == 1 and path[0] == "/"):
        return True
    if len(parts) == 2 and _HOME.fullmatch(parts[0]):
        return True
    if path[0] not in "/~$%" and path[1:2] != ":" and not _REBUILT.isdisjoint(parts):
        return False
    return parts[-1] not in _REBUILT and not parts[-1].endswith(_LEFTOVERS)


def _worth_keeping(search: Part) -> bool:
    """Whether what `find` or `Get-ChildItem` lists could be a loss."""
    if search.program not in FINDERS:
        return True
    rest = search.rest
    starts = list(takewhile(lambda w: not re.match(r"[-!(]|$", w), rest))
    if starts and not any(map(_lost, starts)):
        return False
    options = ("-name", "-iname", "-filter", "-include")
    names = [word for option, word in pairwise(rest) if option.lower() in options]
    others = sum(w in ("-o", "-or") for w in rest)
    odd = len(names) <= others or "!" in rest or "-not" in rest
    return odd or any(map(_lost, names))


def _delete(part: Part, fed: Fed) -> bool:
    program, rest = part.program, part.rest
    places = [w for w in rest if w[:1] != "-"]
    empty = program in ("", ":", "true") or (program == "cat" and places == ["/dev/null"])
    if any(_lost(p) and (empty or ONLY_COPY.search(p)) for p in part.wipes if p[:5] != "/dev/"):
        return True
    if program == "truncate":
        shrinks = re.search(r"(?:-\w*s|--size)[ =]?[-<0]", " ".join(rest))
        return bool(shrinks) and _lost(places[-1] if places else "")
    if program in ("clear-content", "clc"):
        return any(map(_lost, places))
    if program in ("set-content", "out-file"):
        return any(_lost(p) and ONLY_COPY.search(p) for p in places)
    if program == "cp" and places[:1] == ["/dev/null"]:
        return any(map(_lost, places[1:]))
    if program in REMOVE:
        return _remove(program, rest, fed)
    if program == "find":
        removes = any(
            option in ("-exec", "-execdir", "-ok") and name_of(word) in REMOVE | {"shred"}
            for option, word in pairwise(rest)
        )
        return ("-delete" in rest or removes) and _worth_keeping(part)
    if program == "dd":
        return any(re.match(r"of=/dev/(?!null$)", w) for w in rest)
    if program == "rsync":
        return any(w.startswith("--del") for w in rest) and bool(places) and _lost(places[-1])
    if program == "robocopy":
        mirrors = {"/mir", "/purge"} & {w.lower() for w in rest}
        return bool(mirrors) and len(rest) > 1 and _lost(rest[1])
    if program == "format":
        return any(re.fullmatch(r"[A-Za-z]:", w) for w in rest)
    return program in ("shred", "srm", "format-volume", "clear-disk") or program[:4] == "mkfs"


def _remove(program: str, rest: list[str], fed: Fed) -> bool:
    paths, deep = [], program == "rimraf"
    for option, word in pairwise(["", *rest]):
        low = word.lower().split(":")[0]
        if re.match(r"-(?:ea|erroraction|warningaction|include|exclude|filter)$", option, re.I):
            continue
        if word[:1] == "-":
            deep |= bool(re.fullmatch(r"-[fdivwpx]*r[rfdivwpx]*|--recursive|-rec\w*", low))
        elif program in ("rd", "rmdir", "del", "erase") and re.fullmatch(r"(?:/[a-z])+", low):
            deep |= "/s" in low
        else:
            braces = re.fullmatch(r"\{[^{}]*\}", word)
            paths += [p for p in (word[1:-1] if braces else word).split(",") if p]
    if not paths:
        return _worth_keeping(fed.last) if fed.last else deep
    return any(_lost(p) and bool(deep or _EVERY.fullmatch(p) or ONLY_COPY.search(p)) for p in paths)


def _download(part: Part, fed: Fed) -> bool:
    program, rest = part.program, part.rest
    if re.match(r"\$\(|`", program):  # the output itself is the command
        return any(map(unread, outputs_of(Part([program]))))
    if program not in RUNNERS:
        return False
    whole = program in EVALS or (program in SHELLS and has_flag(rest, "c"))
    if any(map(fetches, outputs_of(part, "" if whole else "<"))):
        return True
    if whole and any(
        re.match(r"\$\(|`", w) and any(map(unread, outputs_of(Part([w])))) for w in rest
    ):
        return True
    if not fed.fetched and not fed.hidden:
        return False
    # `| python -m json.tool` and `| node a.js` run your own code on what was downloaded.
    own = r"-[cemprs]|-\w+e" if program in LANGUAGES else r"-\w*c"
    script = any(w[:1] != "-" and not re.fullmatch(r"-\w*o", o) for o, w in pairwise(["", *rest]))
    return (not script or "-s" in rest) and not any(re.fullmatch(own, w) for w in rest)


_LOCAL = re.compile(
    r"(?:\w+://)?(?:[\w-]+\.)*"
    r"(?:localhost|127(?:\.\d+){3}|0\.0\.0\.0|\[::1\]|host\.docker\.internal)"
    r"(?::(?:\d+|\$\{?\w+\}?))?(?:[/?#]|$)",
    re.I,
)
_HOST = re.compile(r"\w+://|localhost\b|[\w-]+(?:\.[\w-]+)+(?:[:/]|$)", re.I)
_ELSEWHERE = re.compile(r"[\w.-]+@[\w.-]+:|[\w.-]{2,}:")  # host:/path or s3://bucket, not C:\
_SOCKET = re.compile(r"/dev/(?:tcp|udp)/(?!localhost/|127\.)")
_GLUED = re.compile(r"-\w*d@|-\w*F[^=]*=[@<]|--[\w-]+=(?:[^=@]*=)?@|--(?:post|body|upload)-file=")
_VALUED = {
    "scp": re.compile(r"-[iPFJlcSoDX]"),
    "rsync": re.compile(r"-[ef]|--(?:rsh|filter|(?:in|ex)clude\S*)"),
}


def _uploads(program: str, option: str, word: str) -> bool:
    """`-d @file`, `-F x=@file` and `-T file`, together or apart."""
    if re.fullmatch(r"--(?:post|body|upload)-file|-infile", option, re.I) or _GLUED.match(word):
        return True
    if program == "curl" and (re.fullmatch(r"-\w*T", option) or re.match(r"-T.", word)):
        return True
    if re.fullmatch(r"-\w*F|--form", option):
        return bool(re.match(r"[^=]*=[@<]", word))
    named = option == "--data-urlencode" and re.match(r"[^=@]*@", word)
    return word[:1] == "@" or bool(named)


def _send(part: Part, fed: Fed) -> bool:
    program, rest = part.program, part.rest
    if any(map(_SOCKET.match, (*part.reads, *part.writes))):
        return True
    if program in FETCH:
        hosts = [w for w in rest if _HOST.match(w)]
        if hosts and all(map(_LOCAL.match, hosts)):
            return False
        files = any(_uploads(program, option, word) for option, word in pairwise(["", *rest]))
        return files or any(map(tells, outputs_of(part)))
    if program in LOOKUPS:
        return any(map(tells, outputs_of(part)))
    if program in TALKERS:
        return bool(fed.last or part.reads or part.given) and not any(map(_LOCAL.match, rest))
    if program in _VALUED:
        value = _VALUED[program].fullmatch
        paths = [w for option, w in pairwise(["", *rest]) if w[:1] != "-" and not value(option)]
        return len(paths) > 1 and bool(_ELSEWHERE.match(paths[-1]))
    if program in STORES:
        verbs = ("cp", "sync", "mv", "copy", "move", "put", "rsync")
        at = next((n for n, w in enumerate(rest) if w in verbs), len(rest))
        first, *others = [w for w in rest[at + 1 :] if w == "-" or w[:1] != "-"] or [""]
        return not _ELSEWHERE.match(first) and any(map(_ELSEWHERE.match, others))
    if program == "git":
        action, words = _git_action(rest)
        return action == "push" and any(re.match(r"\w+://|[\w.-]+@[\w.-]+:", w) for w in words)
    return program == "gh" and rest[:2] == ["gist", "create"]


_FOLDER = re.compile(r"\.|:/|.*/|.*\*.*|(?:.*/)?[a-z][\w-]*")


def _git_action(rest: list[str]) -> tuple[str, list[str]]:
    at = 0
    while at < len(rest) and rest[at][:1] == "-":  # git -C folder, git -c name=value
        at += 2 if rest[at] in ("-C", "-c", "--git-dir", "--work-tree") else 1
    return (rest[at], rest[at + 1 :]) if at < len(rest) else ("", [])


def _git(part: Part, _: Fed) -> bool:
    if part.program != "git":
        return False
    action, rest = _git_action(part.rest)
    said = set(rest)
    if action == "push":
        force = ("--force", "--force-with-lease", "--mirror", "--delete", "--prune")
        forced = has_flag(rest, "fd", *force) or any(re.match(r"\+|:.", w) for w in rest)
        return forced and not said & {"--dry-run", "-n"}
    if action == "clean":
        return has_flag(rest, "f", "--force") and not has_flag(rest, "n", "--dry-run")
    if action in ("checkout", "restore", "switch"):
        if said & {"-f", "--force", "--discard-changes"}:
            return True
        if action == "switch" or (said & {"--staged", "-S"} and not said & {"--worktree", "-W"}):
            return False
        if "--" in rest:
            paths = rest[rest.index("--") + 1 :]
        elif action == "restore":
            paths = [w for w in rest if w[:1] != "-"]
        else:  # a name without a slash at the end may be a branch
            paths = [w for w in rest if w in (".", "*", ":/") or w[-1:] == "/"]
        return any(map(_FOLDER.fullmatch, paths))
    return (
        (action == "reset" and "--hard" in said)
        or (action == "branch" and has_flag(rest, "D"))
        or (action == "rm" and has_flag(rest, "f", "--force"))
        or (action == "stash" and bool({"drop", "clear"} & said))
        or (action == "reflog" and "expire" in said)
        or action in ("filter-branch", "filter-repo")
    )


_WIPES = re.compile(
    r"\bdb[: ](?:drop|reset|wipe|purge)\b|\bmigrate[: ](?:fresh|reset|refresh)\b|\becto\.drop\b"
    r"|\bdatabase drop\b|\bschema:drop\b|\bpg:reset\b|\bmanage\.py (?:flush|reset_db)\b"
    r"|--(?:force-reset|accept-data-loss)\b|\bdowngrade base\b|\bmysqladmin\b.{0,80}\bdrop\b",
    re.I,
)


def _erases_online(part: Part) -> bool:
    """A hosting provider takes one request, and the live database is gone with its backups."""
    said = " ".join([part.program, *part.said])
    if _HERE.search(said):
        return False  # an app that runs on this computer
    return bool(_ASKS_DELETE.search(said) or _MUTATES.search(said))


def _data(part: Part, fed: Fed) -> bool:
    program, rest, said = part.program, part.rest, set(part.rest)
    if program == "gh":
        return rest[:2] == ["repo", "delete"] or (rest[:1] == ["api"] and _erases_online(part))
    if {program, *rest[:2]} & READERS:
        return False
    words = unquoted(" ".join(part.words))
    if wipes_rows(part) or _WIPES.search(words):
        return True
    if fed.sql and DATABASES & {program, *map(name_of, rest)}:
        return True
    if program in ("terraform", "tofu", "terragrunt", "pulumi", "cdk"):
        return bool(said & {"destroy", "-destroy", "--destroy"})
    if program in CLOUDS:
        gone = {"delete", "destroy", "remove", "rm", "uninstall"}
        return any(word.rpartition(":")[2] in gone for word in said)
    if program in FETCH or program in ("http", "https", "xh") or rest[:1] == ["api"]:
        return _erases_online(part)
    if program in ("docker", "podman", "docker-compose"):
        volumes = "down" in said and has_flag(rest, "v", "--volumes")
        return volumes or bool(re.search(r"\b(?:system|volume) prune\b|\bvolume rm\b", words))
    if program == "aws":
        return bool(re.search(r"\bs3 rb\b|\bs3 rm\b.*--recursive|\s(?:delete|terminate)-", words))
    return program == "dropdb"


_HERE = re.compile(r"(?:^|[\s\"'/])(?:localhost|127\.0\.0\.1|\[::1\])(?=[:/\s\"']|$)", re.I)
_ASKS_DELETE = re.compile(
    r"(?:-X|--request|--method|-method)[\s=]*[\"']?DELETE\b|\bDELETE\s+https?:", re.I
)
_MUTATES = re.compile(r"\bmutation\b.*(?:delete|destroy|remove|drop|wipe|reset)", re.I | re.S)
_CHECKS = {"delete": _delete, "download": _download, "send": _send, "git": _git, "data": _data}

# --- Putting it together -------------------------------------------------------------------------


def _inside(part: Part, fed: Fed) -> Iterator[str]:
    """The commands written inside this one."""
    yield from outputs_of(part)
    program, rest = part.program, [unquoted(word) for word in part.rest]
    if program in EVALS | SHELLS or re.match(r"\$\(|`", program):  # it runs what these put out
        yield from (result_of(text).text for text in outputs_of(part))

    def after(pattern: str) -> int:
        return next((n + 1 for n, w in enumerate(rest) if re.fullmatch(pattern, w, re.I)), 0)

    if program in SHELLS | {"su"}:
        at = after(r"-[a-z]*c")
        yield " ".join(rest[at : at + 1]) if at else fed.text
        yield from map(unquoted, part.given)
    elif program in EVALS:
        yield " ".join(rest) or fed.text
    elif program in POWERSHELL:
        yield decoded("".join(rest[at : at + 1])) if (at := after(r"-e(?:c|nc\w*)?")) else ""
        yield " ".join(rest[after(r"-c\w*") :])
    elif program == "cmd":
        yield " ".join(rest[after(r"/[ck]") :])
    elif program == "ssh":
        near = (n for n, w in enumerate(rest) if n and (" " in w or name_of(w) in KNOWN))
        yield " ".join(rest[next(near, len(rest)) :])
    elif program == "wsl" or (program in REMOTES and {"exec", "run"} & set(rest)):
        known = [name_of(w) in KNOWN for w in rest] + [False, False]
        at = next((n for n, is_known in enumerate(known) if is_known), len(rest))
        yield shlex.join(rest[at + known[at + 1] :])  # steps over an image called node
    elif program == "find":
        at = after(r"-(?:exec|execdir|ok)")
        if at and name_of("".join(rest[at : at + 1])) not in REMOVE:
            yield shlex.join(rest[at:])
    elif program in ("trap", "alias"):
        yield re.sub(r"^\w+=", "", "".join(rest[:1]))


def _saves(part: Part, fed: Fed) -> dict[str, str | None]:
    """The files this puts a script in, with its text, or None when nobody has read it."""
    rest, names = part.rest, list(part.writes)
    if downloads(part):
        output = re.compile(r"-\w*o|-O|--output|-OutFile", re.I)
        names += [word for option, word in pairwise(rest) if output.fullmatch(option)]
        names += [w.split("=", 1)[1] for w in rest if w.startswith("--output=")]
        if part.program == "wget" or has_flag(rest, "O", "--remote-name"):
            names += [w for w in rest if "://" in w]
    elif part.program == "tee":
        names += [w for w in rest if w[:1] != "-"]
    out = fed.then(part) if names else fed
    unseen = out.fetched or out.hidden
    return {name_of(n): None if unseen else out.text for n in names if unseen or out.text}


def risk(command: str, asked: list[Risk], depth: int = 0) -> Risk | None:
    """The first of the risks you want to be asked about that this command carries."""
    if not command.strip():
        return None
    if depth > 5:  # nobody nests this deep except to hide something
        return "download" if "download" in asked else None
    if CARRIED_ON.search(command) and (
        found := risk(CARRIED_ON.sub(" ", command), asked, depth + 1)
    ):
        return found
    command = re.sub(r"\$(?:IFS\b|\{IFS\})", " ", re.sub(r"\\\r?\n", "", command))
    text, files = without_text(with_values(command))
    for part, fed in programs_in(text):
        for name in asked:
            if _CHECKS[name](part, fed):
                return name
        scripts = [part.program]
        if part.program in RUNNERS:
            scripts += [name_of(w) for w in part.rest if w[:1] != "-"][:1]
        ran = [files[script] for script in scripts if script in files]
        if None in ran and "download" in asked:
            return "download"
        if part.program in LANGUAGES:
            ran = []  # its own code, which isn't read
        for inner in (*_inside(part, fed), *filter(None, ran)):
            if found := risk(inner, asked, depth + 1):
                return found
        files |= _saves(part, fed)
    return None

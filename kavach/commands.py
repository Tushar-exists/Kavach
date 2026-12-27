"""What a shell command would do. It is read as a shell would read it, not searched for words.

It knows Bash and PowerShell. When it can't tell, as in `rm -rf "$DIR"`, it says there is a risk.
"""

import re
import shlex
from base64 import b64decode
from bisect import bisect_left
from collections.abc import Iterator
from dataclasses import dataclass, field
from itertools import pairwise, takewhile
from typing import Literal

Risk = Literal["delete", "download", "send", "git", "data"]
REASONS: dict[str, str] = {
    "delete": "It deletes files that may not come back.",
    "download": "It runs a script from the internet, or one that is hidden.",
    "send": "It sends files or command output to another computer.",
    "git": "It can overwrite or throw away work in git.",
    "data": "It destroys data or running systems.",
}

# --- Names ---------------------------------------------------------------------------------------

# Made again by a build or an install, so deleting them loses nothing.
_REBUILT = set(
    "node_modules dist build out target coverage htmlcov venv tmp temp .next .nuxt .output .turbo "
    ".cache .parcel-cache .svelte-kit .vite .nyc_output .venv __pycache__ .pytest_cache "
    ".ruff_cache .mypy_cache .tox .eggs .gradle .ds_store".split()
)
_LEFTOVERS = (".egg-info", ".pyc", ".pyo", ".log", ".tmp", ".tsbuildinfo")
_SHELLS = set("sh bash zsh dash ash ksh fish".split())
_EVALS = {"eval", "iex", "invoke-expression"}
_LANGUAGES = set("python py node bun deno perl ruby php".split())
_RUNNERS = _SHELLS | _EVALS | _LANGUAGES | {"source", "."}
_POWERSHELL = {"powershell", "pwsh"}
_FETCH = set("curl wget iwr irm invoke-webrequest invoke-restmethod".split())
_LOOKUPS = {"dig", "nslookup", "host", "ping"}
_TALKERS = set(
    "nc ncat netcat telnet socat ssh sftp ftp mail mailx sendmail mutt http https xh".split()
)
_REMOVE = set("rm remove-item ri rmdir rd del erase rimraf".split())
_FINDERS = {"find", "ls", "dir", "get-childitem", "gci"}
_REMOTES = {"docker", "podman", "kubectl", "wsl"}
_STORES = {"aws", "gsutil", "gcloud", "rclone", "s3cmd", "az"}
_CLOUDS = set(
    "gcloud az doctl heroku fly flyctl firebase railway vercel netlify supabase neonctl pscale "
    "eksctl hcloud serverless sls sst kubectl helm".split()
)
_DATABASES = set("psql mysql mariadb sqlite3 mongosh mongo redis-cli sqlcmd duckdb".split())
# They turn readable text into something else, or back.
_SCRAMBLERS = set("base64 xxd openssl gunzip zcat uudecode rev tr".split())
# What these print says nothing private about this computer.
_HARMLESS = set("uname date arch nproc dpkg lsb_release curl wget".split())
# They pass on part of what they are fed.
_FILTERS = set("jq tr cut head tail sed awk grep sort uniq wc".split())
# They only read or carry text, so SQL in their arguments does nothing.
_READERS = set(
    "grep rg ag ack cat echo printf tee head tail less sed awk git gh wc sort uniq find ls code "
    "jest vitest pytest claude codex".split()
)
# They start another program, which is the one that matters.
_WRAPPERS = set(
    "sudo doas env time nohup command exec xargs nice ionice timeout stdbuf if elif while until ! "
    "builtin setsid watch busybox npx bunx pnpx foreach-object %".split()
)
_BETWEEN = set("{ } then do else done fi esac".split())
_KNOWN = set().union(
    *(_RUNNERS, _POWERSHELL, _FETCH, _LOOKUPS, _TALKERS, _REMOVE, _FINDERS, _REMOTES),
    *(_STORES, _CLOUDS, _DATABASES, _SCRAMBLERS),
    "cmd su dd shred srm scp rsync robocopy git gh terraform tofu dropdb prisma".split(),
)

# --- Reading a command ---------------------------------------------------------------------------

_NEST = r"(?>(?:[^()]|\([^()]*\))*)"  # inside brackets, which may hold one more pair
_PIECE = re.compile(
    rf"""(?P<space>[ \t\r]+)
    |(?P<comment>(?<![^\s;&|()])\#[^\n]*)
    |(?P<output>[$<>]\({_NEST}\)|`[^`]*`)
    |(?P<argument>(?<=[\w"'][ ])\({_NEST}\))
    |(?P<mark>\|\||\|&?|&&|&>>?|(?:(?<!\S)\d)?>(?:\||>?(?:&\d?-?)?)|<<<|<<-?|<>?|[;&()\n`])
    |\$?'(?P<single>[^']*)'
    |\$?"(?P<double>(?>(?:[^"\\$]+|\\.|\$\({_NEST}\)|\$)*))"
    |(?P<path>(?<=[\w.:~*$%}}])\\(?=[\w.*~$%-]))
    |\\(?P<escape>.)
    |(?P<plain>[^\s;&|()<>"'`\\$\#]+|.)""",
    re.X | re.S,
)
_OUTPUT = re.compile(rf"(?P<kind>[$<>])\((?P<nest>{_NEST})\)|`(?P<ticks>[^`]*)`", re.S)
_HEREDOC = re.compile(r"(?<!<)<<-?[ \t]*\\?(['\"]?)(\w+)\1")
_CARRIED_ON = re.compile(r"(?<=[ \t])`\r?\n")  # PowerShell's line break
_SET = re.compile(
    r"(?:^|[;&\n({]|\bexport\b)[ \t]*(\$?)(\w+)[ \t]*=[ \t]*"
    rf"(\"\$\({_NEST}\)\"|\$\({_NEST}\)|`[^`\n]*`|\"[^\"'\n]*\"|'[^\"'\n]*'|[^\s;&|()\"'`]+)"
    r"(?=[ \t]*(?:[;&\n]|$))"
    r"|(?:^|[;\n])[ \t]*\$(?P<shell>\w+)[ \t]*=[ \t]*(?P<runs>[a-zA-Z][^;\n\"']*)"
    r"|\bread[ \t]+(?:-\w+[ \t]+)*(?P<read>\w+)[ \t]*<[ \t]*(?P<file>[^\s;&|<>()]+)"
    rf"|\bfor[ \t]+(?P<each>\w+)[ \t]+in[ \t]+\"?(?P<items>\$\({_NEST}\)|`[^`\n]*`)"
)


@dataclass
class _Part:
    """One program in a pipeline."""

    said: list[str] = field(default_factory=list)  # as it was written
    words: list[str] = field(default_factory=list)  # without `sudo` and the like in front
    reads: list[str] = field(default_factory=list)  # < file
    given: list[str] = field(default_factory=list)  # <<< text
    writes: list[str] = field(default_factory=list)  # > file or >> file
    wipes: list[str] = field(default_factory=list)  # > file

    @property
    def program(self) -> str:
        return self.words[0] if self.words else ""

    @property
    def rest(self) -> list[str]:
        return self.words[1:]


def _hush(text: str) -> str:
    """Inside quotes these characters do nothing, so they are swapped for ones without meaning."""
    return re.sub(r"[$`]|[<>](?=\()", lambda m: chr(ord(m.group()) + 0xE000), text)


def _plain(text: str) -> str:
    return re.sub("[\ue000-\ue07f]", lambda m: chr(ord(m.group()) - 0xE000), text)


def _name(word: str) -> str:
    if "(" in word or "`" in word:
        return word
    name = re.split(r"[\\/]", word)[-1].lower().removesuffix(".exe")
    name = re.sub(r"^(python|node|ruby|perl|php)[\d.]+$", r"\1", name)
    joined = word.replace("\\", "").lower()  # in Bash, r\m is another way to write rm
    return joined if name not in _KNOWN and joined in _KNOWN else name


def _words(text: str) -> Iterator[tuple[str, bool]]:
    """Each word, and with True each mark between words, such as `|` and `;`."""
    word: list[str] = []
    for match in _PIECE.finditer(text):
        kind = match.lastgroup
        if kind in ("space", "comment", "mark"):
            if word:
                yield "".join(word), False
                word = []
            if kind == "mark":
                yield match.group(), True
        elif kind in ("single", "escape"):
            word.append(_hush(match[kind]))
        elif kind == "double":
            inner = re.sub(r"\\([\"\\$`])", lambda m: _hush(m[1]), match[kind])
            word.append(re.sub(r"[<>](?=\()", lambda m: chr(ord(m.group()) + 0xE000), inner))
        elif kind == "argument":  # PowerShell's `iex (irm ...)` means the same as `$(...)`
            word.append(f"${match.group()}")
        else:
            word.append(match.group())
    if word:
        yield "".join(word), False


def _command(words: list[str]) -> list[str]:
    """The program and its arguments, without `sudo`, `FOO=1` and the like in front."""
    if words and re.fullmatch(r"\{[^{}]*,[^{}]*\}", words[0]):  # {rm,-rf,x} is rm -rf x
        words = [*words[0][1:-1].split(","), *words[1:]]
    at, wrapped = 0, False
    while at < len(words):
        if _name(words[at]) in _WRAPPERS:
            wrapped = True
        elif not re.match(r"[A-Za-z_]\w*=" + (r"|[-+\d]" if wrapped else ""), words[at]):
            break
        at += 1
    if wrapped and 0 < at < len(words) and words[at - 1][:1] == "-":
        # `sudo -u root rm`: the value of an option is in the way
        near = range(at, min(at + 5, len(words)))
        at = next((n for n in near if _name(words[n]) in _KNOWN), at)
    return [_name(words[at]), *words[at + 1 :]] if at < len(words) else []


def _programs(text: str) -> Iterator[tuple[_Part, "_Fed"]]:
    """Each program, with what reaches it through a pipe."""
    part, target, fed, piped, over = _Part(), None, _Fed(), False, False
    groups = [(_Fed(), _Fed())]  # for each open bracket, what reaches it and what comes out
    closed = None  # what came out of the brackets that have just closed
    for piece, mark in [*_words(text), (";", True)]:
        if mark and re.match(r"\d?>|&>|<", piece):
            if re.search(r"&[\d-]+$", piece):  # 2>&1
                target = None
            elif piece in ("<<", "<<-"):
                target = []  # the word that ends the text
            elif piece == "<<<":
                target = part.given
            else:
                target = part.reads if piece[0] == "<" else part.writes
                over = piece in (">", "1>", ">|", "&>")
            continue
        if not mark and target is not None:
            if target is part.writes and over:
                part.wipes.append(piece)
            target.append(piece)
            target = None
            continue
        if not mark and piece not in _BETWEEN:
            part.said.append(piece)
            continue
        empty = not (part.said or part.reads or part.given or part.writes)
        if piece == "\n" and piped and empty:
            continue  # the pipe goes on, on the next line
        came = closed
        if not empty:
            part.words = _command(part.said)
            into = fed
            if closed and not part.said:  # { echo a; } > file
                into = closed
                part.wipes = [path for path in part.wipes if _ONLY_COPY.search(path)]
            yield part, into
            came = into.then(part)
        part, target, closed = _Part(), None, None
        if piece in ("|", "|&"):
            fed, piped = came or _Fed(), True
            continue
        reaches, out = groups[-1]
        if came:
            groups[-1] = (reaches, out.and_also(came))
        if piece in ("(", "{"):
            groups.append((fed if empty else reaches, _Fed()))
        elif piece in (")", "}") and len(groups) > 1:
            closed = groups.pop()[1]
        elif piece in ("done", "fi", "esac"):
            closed = groups[-1][1]
        fed, piped = groups[-1][0], False


def _outputs(part: _Part, only: str = "") -> Iterator[str]:
    """Commands whose output becomes part of this one, as in "$(...)"."""
    for word in (*part.said, *part.given):
        for match in _OUTPUT.finditer(word):
            if not only or match["kind"] == only:
                yield match["nest"] if match["ticks"] is None else match["ticks"]


def _with_values(command: str) -> str:
    """Puts in the value of a variable that the command itself sets."""
    at, most = 0, 2 * len(command) + 20_000
    for _ in range(30):
        if len(command) > most or not (match := _SET.search(command, at)):
            break
        at = match.end()
        name = match[2] or match["shell"] or match["read"] or match["each"]
        value = (match[3] or match["items"] or "").strip("\"'")
        if match["shell"]:
            value = f"$({match['runs']})"
        elif match["read"]:
            value = f"$(cat {match['file']})"
        output = re.match(r"\$\(|`", value)
        if "$(mktemp" in value:
            output, value = None, "/tmp/new"
        # What a command puts out is followed everywhere. A plain value counts if it is set once.
        mentions = rf"(?<![\w:]){name}\b(?=\s*=)|(?<![$\w{{:]){name}\b"
        plain = "$" not in value and "`" not in value and len(re.findall(mentions, command)) == 1
        if output or plain:
            used = rf"\$(?:{name}\b|\{{{name}\}})"
            command = command[:at] + re.sub(used, lambda _, v=value: v, command[at:])
    return command


def _without_text(command: str) -> tuple[str, dict[str, str | None]]:
    """Leaves out text that is only written to a file, and says which file has it."""
    lines, files = command.split("\n"), {}
    ends: dict[str, list[int]] = {}
    for n, line in enumerate(lines):
        ends.setdefault(line.strip(), []).append(n)
        if line[:2] in ("'@", '"@'):  # the end of a here-string in PowerShell
            ends.setdefault(line[:2], []).append(n)
    out, n = [], 0
    while n < len(lines):
        line = lines[n]
        n += 1
        start = _HEREDOC.search(line)
        here = line.rstrip()[-2:] if line.rstrip()[-2:] in ("@'", '@"') else ""
        places = ends.get(here[::-1] if here else start[2] if start else "", [])
        at = bisect_left(places, n)
        if not (here or start) or at == len(places):  # no such text, or it never ends
            out.append(line)
            continue
        body, close = "\n".join(lines[n : places[at]]), lines[places[at]]
        n = places[at] + 1
        if here:
            quoted = shlex.quote(body) if here == "@'" else '"' + body.replace('"', r"\"") + '"'
            out.append(line.rstrip()[:-2] + quoted + close[2:])
            continue
        parts = [part for part, _ in _programs(line)]
        programs = {_name(word) for part in parts for word in part.said}
        if programs & (_SHELLS | {"ssh"}):  # it runs
            out += [line, body]
        elif programs & _DATABASES:
            out.append(f"{line[: start.start()]} {shlex.quote(body)} {line[start.end() :]}")
        else:
            out.append(line)
            for part in parts:
                named = [w for w in part.rest if w[:1] != "-"] if part.program == "tee" else []
                files |= {_name(name): body for name in (*part.writes, *named)}
    return "\n".join(out), files


def _flags(words: list[str], letters: str, *names: str) -> bool:
    """`-rf`, `-r -f` and `--recursive` all count."""
    return any(
        w.split("=")[0] in names or (re.fullmatch(r"-[A-Za-z]+", w) and set(letters) & set(w))
        for w in words
    )


def _decoded(text: str) -> str:
    text = re.sub(r"\s", "", text)
    try:
        raw = b64decode(text + "=" * (-len(text) % 4), validate=True)
        return raw.decode("utf-16-le" if b"\0" in raw else "utf-8")
    except ValueError:
        return ""


# --- What comes down a pipe ----------------------------------------------------------------------

_SQL = re.compile(
    r"\bdrop\s+(?:table|database|schema|collection|column)\b|\btruncate\s+(?:table\s+)?\w"
    r"|\bflush(?:all|db)\b|\bdropdatabase\b|\bdelete\s+from\s+[\w.\"`]+\s*(?:;|$)"
    r"|\bupdate\s+[\w.\"`]+\s+set\b(?:(?!\bwhere\b)[^;]){0,300}(?:;|$)",
    re.I,
)


_ESCAPE = re.compile(r"\\x([0-9a-f]{1,2})|\\0?([0-7]{3})", re.I)


@dataclass(frozen=True)
class _Fed:
    """What has come down the pipe so far."""

    last: _Part | None = None
    text: str = ""  # when the command itself shows it
    fetched: bool = False
    hidden: bool = False
    sql: bool = False

    def then(self, part: _Part) -> "_Fed":
        """What comes out when this goes into a program."""
        text, hidden = self.text, self.hidden
        if part.program in ("echo", "printf"):
            text = re.sub(r"^(?:-\w+ )+", "", _plain(" ".join(part.rest)))
            text = _ESCAPE.sub(lambda m: chr(int(m[1], 16) if m[1] else int(m[2], 8)), text)
        elif part.program == "base64" and (text := "".join(part.given) or text):
            text = _decoded(text)
            hidden = hidden or not text
        elif part.program in _SCRAMBLERS:
            text, hidden = "", True
        fetched = self.fetched or _downloads(part) or any(map(_fetches, _outputs(part)))
        return _Fed(part, text, fetched, hidden, self.sql or _wipes_rows(part))

    def and_also(self, other: "_Fed") -> "_Fed":
        """Two outputs, one after the other."""
        text = f"{self.text}\n{other.text}" if self.text and other.text else self.text or other.text
        long = len(text) > 100_000
        return _Fed(
            other.last,
            "" if long else text,
            self.fetched or other.fetched,
            self.hidden or other.hidden or long,
            self.sql or other.sql,
        )


def _wipes_rows(part: _Part) -> bool:
    words = [_plain(word) for word in (*part.words, *part.given)]
    return any(map(_SQL.search, (*words, " ".join(words))))


def _downloads(part: _Part) -> bool:
    client = part.program == "new-object" and "webclient" in " ".join(part.rest).lower()
    return part.program in _FETCH or client


def _fetches(text: str) -> bool:
    return any(_downloads(part) for part, _ in _programs(text))


def _result(text: str) -> _Fed:
    """What some commands put out, all together."""
    out = _Fed()
    for part, fed in _programs(text):
        out = out.and_also(fed.then(part))
    return out


def _unread(text: str) -> bool:
    out = _result(text)
    return out.fetched or out.hidden


def _tells(text: str) -> bool:
    """Whether a command's output could say something private."""
    parts = list(_programs(text))
    return not parts or any(_private(part, fed) for part, fed in parts)


def _private(part: _Part, fed: _Fed) -> bool:
    if part.reads or any(map(_ONLY_COPY.search, part.rest)) or any(map(_tells, _outputs(part))):
        return True
    if part.program in ("echo", "printf"):
        return any(re.search(r"\$\{?\w", word) for word in part.rest)
    if part.program == "git":
        return part.rest[:1] not in (["rev-parse"], ["describe"])
    return part.program not in _HARMLESS and not (fed.last and part.program in _FILTERS)


# --- The five risks ------------------------------------------------------------------------------

_TEMP = re.compile(
    r"(?:^/(?:private/)?(?:var/)?tmp|^\$\{?tmpdir(?::-/tmp)?\}?|^\$env:te?mp|^%te?mp%"
    r"|/appdata/local/temp|^/var/folders/[^/]+/[^/]+/t)/[^/*]",
    re.I,
)
_HOME = re.compile(r"~|\$home|\$\{home\}|\$env:userprofile|%userprofile%|[a-z]:")
_EVERY = re.compile(r"(?:.*[\\/])?\*(?:\.\*)?")
_ONLY_COPY = re.compile(  # git rarely has these
    r"(?:^|[\\/])(?:\.env(?!.*(?:example|sample|template))[\w.]*|id_(?:rsa|ed25519|ecdsa))$"
    r"|\.(?:db|sqlite3?|tfstate|pem|key|p12|pfx|kdbx)$",
    re.I,
)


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


def _worth_keeping(search: _Part) -> bool:
    """Whether what `find` or `Get-ChildItem` lists could be a loss."""
    if search.program not in _FINDERS:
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


def _delete(part: _Part, fed: _Fed) -> bool:
    program, rest = part.program, part.rest
    places = [w for w in rest if w[:1] != "-"]
    empty = program in ("", ":", "true") or (program == "cat" and places == ["/dev/null"])
    if any(_lost(p) and (empty or _ONLY_COPY.search(p)) for p in part.wipes if p[:5] != "/dev/"):
        return True
    if program == "truncate":
        shrinks = re.search(r"(?:-\w*s|--size)[ =]?[-<0]", " ".join(rest))
        return bool(shrinks) and _lost(places[-1] if places else "")
    if program in ("clear-content", "clc"):
        return any(map(_lost, places))
    if program in ("set-content", "out-file"):
        return any(_lost(p) and _ONLY_COPY.search(p) for p in places)
    if program == "cp" and places[:1] == ["/dev/null"]:
        return any(map(_lost, places[1:]))
    if program in _REMOVE:
        return _remove(program, rest, fed)
    if program == "find":
        removes = any(
            option in ("-exec", "-execdir", "-ok") and _name(word) in _REMOVE | {"shred"}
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


def _remove(program: str, rest: list[str], fed: _Fed) -> bool:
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
    return any(
        _lost(p) and bool(deep or _EVERY.fullmatch(p) or _ONLY_COPY.search(p)) for p in paths
    )


def _download(part: _Part, fed: _Fed) -> bool:
    program, rest = part.program, part.rest
    if re.match(r"\$\(|`", program):  # the output itself is the command
        return any(map(_unread, _outputs(_Part([program]))))
    if program not in _RUNNERS:
        return False
    whole = program in _EVALS or (program in _SHELLS and _flags(rest, "c"))
    if any(map(_fetches, _outputs(part, "" if whole else "<"))):
        return True
    if whole and any(
        re.match(r"\$\(|`", w) and any(map(_unread, _outputs(_Part([w])))) for w in rest
    ):
        return True
    if not fed.fetched and not fed.hidden:
        return False
    # `| python -m json.tool` and `| node a.js` run your own code on what was downloaded.
    own = r"-[cemprs]|-\w+e" if program in _LANGUAGES else r"-\w*c"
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


def _send(part: _Part, fed: _Fed) -> bool:
    program, rest = part.program, part.rest
    if any(map(_SOCKET.match, (*part.reads, *part.writes))):
        return True
    if program in _FETCH:
        hosts = [w for w in rest if _HOST.match(w)]
        if hosts and all(map(_LOCAL.match, hosts)):
            return False
        files = any(_uploads(program, option, word) for option, word in pairwise(["", *rest]))
        return files or any(map(_tells, _outputs(part)))
    if program in _LOOKUPS:
        return any(map(_tells, _outputs(part)))
    if program in _TALKERS:
        return bool(fed.last or part.reads or part.given) and not any(map(_LOCAL.match, rest))
    if program in _VALUED:
        value = _VALUED[program].fullmatch
        paths = [w for option, w in pairwise(["", *rest]) if w[:1] != "-" and not value(option)]
        return len(paths) > 1 and bool(_ELSEWHERE.match(paths[-1]))
    if program in _STORES:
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


def _git(part: _Part, _: _Fed) -> bool:
    if part.program != "git":
        return False
    action, rest = _git_action(part.rest)
    said = set(rest)
    if action == "push":
        force = ("--force", "--force-with-lease", "--mirror", "--delete", "--prune")
        forced = _flags(rest, "fd", *force) or any(re.match(r"\+|:.", w) for w in rest)
        return forced and not said & {"--dry-run", "-n"}
    if action == "clean":
        return _flags(rest, "f", "--force") and not _flags(rest, "n", "--dry-run")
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
        or (action == "branch" and _flags(rest, "D"))
        or (action == "rm" and _flags(rest, "f", "--force"))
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


def _erases_online(part: _Part) -> bool:
    """A hosting provider takes one request, and the live database is gone with its backups."""
    said = " ".join([part.program, *part.said])
    if _HERE.search(said):
        return False  # an app that runs on this computer
    return bool(_ASKS_DELETE.search(said) or _MUTATES.search(said))


def _data(part: _Part, fed: _Fed) -> bool:
    program, rest, said = part.program, part.rest, set(part.rest)
    if program == "gh":
        return rest[:2] == ["repo", "delete"] or (rest[:1] == ["api"] and _erases_online(part))
    if {program, *rest[:2]} & _READERS:
        return False
    words = _plain(" ".join(part.words))
    if _wipes_rows(part) or _WIPES.search(words):
        return True
    if fed.sql and _DATABASES & {program, *map(_name, rest)}:
        return True
    if program in ("terraform", "tofu", "terragrunt", "pulumi", "cdk"):
        return bool(said & {"destroy", "-destroy", "--destroy"})
    if program in _CLOUDS:
        gone = {"delete", "destroy", "remove", "rm", "uninstall"}
        return any(word.rpartition(":")[2] in gone for word in said)
    if program in _FETCH or program in ("http", "https", "xh") or rest[:1] == ["api"]:
        return _erases_online(part)
    if program in ("docker", "podman", "docker-compose"):
        volumes = "down" in said and _flags(rest, "v", "--volumes")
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


def _inside(part: _Part, fed: _Fed) -> Iterator[str]:
    """The commands written inside this one."""
    yield from _outputs(part)
    program, rest = part.program, [_plain(word) for word in part.rest]
    if program in _EVALS | _SHELLS or re.match(r"\$\(|`", program):  # it runs what these put out
        yield from (_result(text).text for text in _outputs(part))

    def after(pattern: str) -> int:
        return next((n + 1 for n, w in enumerate(rest) if re.fullmatch(pattern, w, re.I)), 0)

    if program in _SHELLS | {"su"}:
        at = after(r"-[a-z]*c")
        yield " ".join(rest[at : at + 1]) if at else fed.text
        yield from map(_plain, part.given)
    elif program in _EVALS:
        yield " ".join(rest) or fed.text
    elif program in _POWERSHELL:
        yield _decoded("".join(rest[at : at + 1])) if (at := after(r"-e(?:c|nc\w*)?")) else ""
        yield " ".join(rest[after(r"-c\w*") :])
    elif program == "cmd":
        yield " ".join(rest[after(r"/[ck]") :])
    elif program == "ssh":
        near = (n for n, w in enumerate(rest) if n and (" " in w or _name(w) in _KNOWN))
        yield " ".join(rest[next(near, len(rest)) :])
    elif program == "wsl" or (program in _REMOTES and {"exec", "run"} & set(rest)):
        known = [_name(w) in _KNOWN for w in rest] + [False, False]
        at = next((n for n, is_known in enumerate(known) if is_known), len(rest))
        yield shlex.join(rest[at + known[at + 1] :])  # steps over an image called node
    elif program == "find":
        at = after(r"-(?:exec|execdir|ok)")
        if at and _name("".join(rest[at : at + 1])) not in _REMOVE:
            yield shlex.join(rest[at:])
    elif program in ("trap", "alias"):
        yield re.sub(r"^\w+=", "", "".join(rest[:1]))


def _saves(part: _Part, fed: _Fed) -> dict[str, str | None]:
    """The files this puts a script in, with its text, or None when nobody has read it."""
    rest, names = part.rest, list(part.writes)
    if _downloads(part):
        output = re.compile(r"-\w*o|-O|--output|-OutFile", re.I)
        names += [word for option, word in pairwise(rest) if output.fullmatch(option)]
        names += [w.split("=", 1)[1] for w in rest if w.startswith("--output=")]
        if part.program == "wget" or _flags(rest, "O", "--remote-name"):
            names += [w for w in rest if "://" in w]
    elif part.program == "tee":
        names += [w for w in rest if w[:1] != "-"]
    out = fed.then(part) if names else fed
    unread = out.fetched or out.hidden
    return {_name(n): None if unread else out.text for n in names if unread or out.text}


def risk(command: str, asked: list[Risk], depth: int = 0) -> Risk | None:
    """The first of the risks you want to be asked about that this command carries."""
    if not command.strip():
        return None
    if depth > 5:  # nobody nests this deep except to hide something
        return "download" if "download" in asked else None
    if _CARRIED_ON.search(command) and (
        found := risk(_CARRIED_ON.sub(" ", command), asked, depth + 1)
    ):
        return found
    command = re.sub(r"\$(?:IFS\b|\{IFS\})", " ", re.sub(r"\\\r?\n", "", command))
    text, files = _without_text(_with_values(command))
    for part, fed in _programs(text):
        for name in asked:
            if _CHECKS[name](part, fed):
                return name
        scripts = [part.program]
        if part.program in _RUNNERS:
            scripts += [_name(w) for w in part.rest if w[:1] != "-"][:1]
        ran = [files[script] for script in scripts if script in files]
        if None in ran and "download" in asked:
            return "download"
        if part.program in _LANGUAGES:
            ran = []  # its own code, which isn't read
        for inner in (*_inside(part, fed), *filter(None, ran)):
            if found := risk(inner, asked, depth + 1):
                return found
        files |= _saves(part, fed)
    return None

"""Reads a shell command the way a shell would: its programs, its pipes and what runs inside it.

It knows Bash and PowerShell. Nothing is ever run.
"""

import re
import shlex
from base64 import b64decode
from bisect import bisect_left
from collections.abc import Iterator
from dataclasses import dataclass, field

# --- Names ---------------------------------------------------------------------------------------

SHELLS = set("sh bash zsh dash ash ksh fish".split())
EVALS = {"eval", "iex", "invoke-expression"}
LANGUAGES = set("python py node bun deno perl ruby php".split())
RUNNERS = SHELLS | EVALS | LANGUAGES | {"source", "."}
POWERSHELL = {"powershell", "pwsh"}
FETCH = set("curl wget iwr irm invoke-webrequest invoke-restmethod".split())
LOOKUPS = {"dig", "nslookup", "host", "ping"}
TALKERS = set(
    "nc ncat netcat telnet socat ssh sftp ftp mail mailx sendmail mutt http https xh".split()
)
REMOVE = set("rm remove-item ri rmdir rd del erase rimraf".split())
FINDERS = {"find", "ls", "dir", "get-childitem", "gci"}
REMOTES = {"docker", "podman", "kubectl", "wsl"}
STORES = {"aws", "gsutil", "gcloud", "rclone", "s3cmd", "az"}
CLOUDS = set(
    "gcloud az doctl heroku fly flyctl firebase railway vercel netlify supabase neonctl pscale "
    "eksctl hcloud serverless sls sst kubectl helm".split()
)
DATABASES = set("psql mysql mariadb sqlite3 mongosh mongo redis-cli sqlcmd duckdb".split())
# They turn readable text into something else, or back.
_SCRAMBLERS = set("base64 xxd openssl gunzip zcat uudecode rev tr".split())
# What these print says nothing private about this computer.
_HARMLESS = set("uname date arch nproc dpkg lsb_release curl wget".split())
# They pass on part of what they are fed.
_FILTERS = set("jq tr cut head tail sed awk grep sort uniq wc".split())
# They only read or carry text, so SQL in their arguments does nothing.
READERS = set(
    "grep rg ag ack cat echo printf tee head tail less sed awk git gh wc sort uniq find ls code "
    "jest vitest pytest claude codex".split()
)
# They start another program, which is the one that matters.
_WRAPPERS = set(
    "sudo doas env time nohup command exec xargs nice ionice timeout stdbuf if elif while until ! "
    "builtin setsid watch busybox npx bunx pnpx foreach-object %".split()
)
_BETWEEN = set("{ } then do else done fi esac".split())
KNOWN = set().union(
    *(RUNNERS, POWERSHELL, FETCH, LOOKUPS, TALKERS, REMOVE, FINDERS, REMOTES),
    *(STORES, CLOUDS, DATABASES, _SCRAMBLERS),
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
CARRIED_ON = re.compile(r"(?<=[ \t])`\r?\n")  # PowerShell's line break
_SET = re.compile(
    r"(?:^|[;&\n({]|\bexport\b)[ \t]*(\$?)(\w+)[ \t]*=[ \t]*"
    rf"(\"\$\({_NEST}\)\"|\$\({_NEST}\)|`[^`\n]*`|\"[^\"'\n]*\"|'[^\"'\n]*'|[^\s;&|()\"'`]+)"
    r"(?=[ \t]*(?:[;&\n]|$))"
    r"|(?:^|[;\n])[ \t]*\$(?P<shell>\w+)[ \t]*=[ \t]*(?P<runs>[a-zA-Z][^;\n\"']*)"
    r"|\bread[ \t]+(?:-\w+[ \t]+)*(?P<read>\w+)[ \t]*<[ \t]*(?P<file>[^\s;&|<>()]+)"
    rf"|\bfor[ \t]+(?P<each>\w+)[ \t]+in[ \t]+\"?(?P<items>\$\({_NEST}\)|`[^`\n]*`)"
)


@dataclass
class Part:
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


def unquoted(text: str) -> str:
    return re.sub("[\ue000-\ue07f]", lambda m: chr(ord(m.group()) - 0xE000), text)


def name_of(word: str) -> str:
    if "(" in word or "`" in word:
        return word
    name = re.split(r"[\\/]", word)[-1].lower().removesuffix(".exe")
    name = re.sub(r"^(python|node|ruby|perl|php)[\d.]+$", r"\1", name)
    joined = word.replace("\\", "").lower()  # in Bash, r\m is another way to write rm
    return joined if name not in KNOWN and joined in KNOWN else name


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
        if name_of(words[at]) in _WRAPPERS:
            wrapped = True
        elif not re.match(r"[A-Za-z_]\w*=" + (r"|[-+\d]" if wrapped else ""), words[at]):
            break
        at += 1
    if wrapped and 0 < at < len(words) and words[at - 1][:1] == "-":
        # `sudo -u root rm`: the value of an option is in the way
        near = range(at, min(at + 5, len(words)))
        at = next((n for n in near if name_of(words[n]) in KNOWN), at)
    return [name_of(words[at]), *words[at + 1 :]] if at < len(words) else []


def programs_in(text: str) -> Iterator[tuple[Part, "Fed"]]:
    """Each program, with what reaches it through a pipe."""
    part, target, fed, piped, over = Part(), None, Fed(), False, False
    groups = [(Fed(), Fed())]  # for each open bracket, what reaches it and what comes out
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
                part.wipes = [path for path in part.wipes if ONLY_COPY.search(path)]
            yield part, into
            came = into.then(part)
        part, target, closed = Part(), None, None
        if piece in ("|", "|&"):
            fed, piped = came or Fed(), True
            continue
        reaches, out = groups[-1]
        if came:
            groups[-1] = (reaches, out.and_also(came))
        if piece in ("(", "{"):
            groups.append((fed if empty else reaches, Fed()))
        elif piece in (")", "}") and len(groups) > 1:
            closed = groups.pop()[1]
        elif piece in ("done", "fi", "esac"):
            closed = groups[-1][1]
        fed, piped = groups[-1][0], False


def outputs_of(part: Part, only: str = "") -> Iterator[str]:
    """Commands whose output becomes part of this one, as in "$(...)"."""
    for word in (*part.said, *part.given):
        for match in _OUTPUT.finditer(word):
            if not only or match["kind"] == only:
                yield match["nest"] if match["ticks"] is None else match["ticks"]


def with_values(command: str) -> str:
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


def without_text(command: str) -> tuple[str, dict[str, str | None]]:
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
        parts = [part for part, _ in programs_in(line)]
        programs = {name_of(word) for part in parts for word in part.said}
        if programs & (SHELLS | {"ssh"}):  # it runs
            out += [line, body]
        elif programs & DATABASES:
            out.append(f"{line[: start.start()]} {shlex.quote(body)} {line[start.end() :]}")
        else:
            out.append(line)
            for part in parts:
                named = [w for w in part.rest if w[:1] != "-"] if part.program == "tee" else []
                files |= {name_of(name): body for name in (*part.writes, *named)}
    return "\n".join(out), files


def has_flag(words: list[str], letters: str, *names: str) -> bool:
    """`-rf`, `-r -f` and `--recursive` all count."""
    return any(
        w.split("=")[0] in names or (re.fullmatch(r"-[A-Za-z]+", w) and set(letters) & set(w))
        for w in words
    )


def decoded(text: str) -> str:
    text = re.sub(r"\s", "", text)
    try:
        raw = b64decode(text + "=" * (-len(text) % 4), validate=True)
        return raw.decode("utf-16-le" if b"\0" in raw else "utf-8")
    except ValueError:
        return ""


# --- What comes down a pipe ----------------------------------------------------------------------

ONLY_COPY = re.compile(  # git rarely has these
    r"(?:^|[\\/])(?:\.env(?!.*(?:example|sample|template))[\w.]*|id_(?:rsa|ed25519|ecdsa))$"
    r"|\.(?:db|sqlite3?|tfstate|pem|key|p12|pfx|kdbx)$",
    re.I,
)
_SQL = re.compile(
    r"\bdrop\s+(?:table|database|schema|collection|column)\b|\btruncate\s+(?:table\s+)?\w"
    r"|\bflush(?:all|db)\b|\bdropdatabase\b|\bdelete\s+from\s+[\w.\"`]+\s*(?:;|$)"
    r"|\bupdate\s+[\w.\"`]+\s+set\b(?:(?!\bwhere\b)[^;]){0,300}(?:;|$)",
    re.I,
)


_ESCAPE = re.compile(r"\\x([0-9a-f]{1,2})|\\0?([0-7]{3})", re.I)


@dataclass(frozen=True)
class Fed:
    """What has come down the pipe so far."""

    last: Part | None = None
    text: str = ""  # when the command itself shows it
    fetched: bool = False
    hidden: bool = False
    sql: bool = False

    def then(self, part: Part) -> "Fed":
        """What comes out when this goes into a program."""
        text, hidden = self.text, self.hidden
        if part.program in ("echo", "printf"):
            text = re.sub(r"^(?:-\w+ )+", "", unquoted(" ".join(part.rest)))
            text = _ESCAPE.sub(lambda m: chr(int(m[1], 16) if m[1] else int(m[2], 8)), text)
        elif part.program == "base64" and (text := "".join(part.given) or text):
            text = decoded(text)
            hidden = hidden or not text
        elif part.program in _SCRAMBLERS:
            text, hidden = "", True
        fetched = self.fetched or downloads(part) or any(map(fetches, outputs_of(part)))
        return Fed(part, text, fetched, hidden, self.sql or wipes_rows(part))

    def and_also(self, other: "Fed") -> "Fed":
        """Two outputs, one after the other."""
        text = f"{self.text}\n{other.text}" if self.text and other.text else self.text or other.text
        long = len(text) > 100_000
        return Fed(
            other.last,
            "" if long else text,
            self.fetched or other.fetched,
            self.hidden or other.hidden or long,
            self.sql or other.sql,
        )


def wipes_rows(part: Part) -> bool:
    words = [unquoted(word) for word in (*part.words, *part.given)]
    return any(map(_SQL.search, (*words, " ".join(words))))


def downloads(part: Part) -> bool:
    client = part.program == "new-object" and "webclient" in " ".join(part.rest).lower()
    return part.program in FETCH or client


def fetches(text: str) -> bool:
    return any(downloads(part) for part, _ in programs_in(text))


def result_of(text: str) -> Fed:
    """What some commands put out, all together."""
    out = Fed()
    for part, fed in programs_in(text):
        out = out.and_also(fed.then(part))
    return out


def unread(text: str) -> bool:
    out = result_of(text)
    return out.fetched or out.hidden


def tells(text: str) -> bool:
    """Whether a command's output could say something private."""
    parts = list(programs_in(text))
    return not parts or any(_private(part, fed) for part, fed in parts)


def _private(part: Part, fed: Fed) -> bool:
    if part.reads or any(map(ONLY_COPY.search, part.rest)) or any(map(tells, outputs_of(part))):
        return True
    if part.program in ("echo", "printf"):
        return any(re.search(r"\$\{?\w", word) for word in part.rest)
    if part.program == "git":
        return part.rest[:1] not in (["rev-parse"], ["describe"])
    return part.program not in _HARMLESS and not (fed.last and part.program in _FILTERS)

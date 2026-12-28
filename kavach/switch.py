"""`kavach on`: guards a project from now on, whatever its owner types later.

A guard that has to be remembered is forgotten within a week. So this puts Kavach where a project
already looks: in Claude Code's settings for this folder, and in the script that starts the app.
`kavach off` puts everything back.
"""

import contextlib
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

from . import launch
from .keys import Keys
from .locked import loose, still_locked
from .scan import browser, read_project

SETTINGS = Path(".claude/settings.local.json")
CURSOR = Path(".cursor/hooks.json")
ASK = "kavach/cursor.py"
WORKFLOW = Path(".github/workflows/kavach.yml")
UP = "-m kavach up"
SPARE = ":unguarded"
ONLINE = "https://tushar-exists.github.io/Kavach/#docs/online"
STARTERS = (
    ("manage.py", r"django", ["python", "manage.py", "runserver"]),
    ("*.py", r"^\s*(?:import|from)\s+streamlit\b", ["streamlit", "run", "{file}"]),
    ("*.py", r"^(\w+)\s*(?::\s*\w+\s*)?=\s*FastAPI\(", ["uvicorn", "{module}:{found}", "--reload"]),
    ("*.py", r"\.launch\(|\.run\(|__name__\s*==", ["python", "{file}"]),
)
FIRST = ("app.py", "main.py", "server.py", "bot.py", "agent.py")


def _load(file: Path) -> dict:
    try:
        found = json.loads(file.read_text("utf-8"))
    except (OSError, ValueError):
        return {}
    return found if isinstance(found, dict) else {}


def _save(file: Path, found: dict) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps(found, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def known(home: Path | None = None) -> dict[str, dict]:
    """The projects that are switched on, by folder."""
    return _load((home or launch.HOME) / "on.json")


def remembered(folder: Path) -> list[str]:
    """What starts the app in this folder, for `kavach run` without anything after it."""
    return known().get(str(folder), {}).get("command", [])


# Claude Code


def _ours(address: object) -> bool:
    return isinstance(address, str) and launch.ours(address)


def _hook() -> dict:
    python = sys.executable.replace("\\", "/")
    return {"type": "command", "command": f'"{python}" -P {UP}', "timeout": 100}


def _without_hook(hooks: dict) -> dict:
    kept = []
    for group in hooks.get("SessionStart", []):
        left = [h for h in group.get("hooks", []) if UP not in str(h.get("command", ""))]
        if left:
            kept.append({**group, "hooks": left})
    rest = {name: value for name, value in hooks.items() if name != "SessionStart"}
    return {**rest, "SessionStart": kept} if kept else rest


def _readable(file: Path) -> bool:
    """A file with a mistake or a comment in it is someone's work, so it's never written over."""
    if not file.exists():
        return True
    found = _load(file)
    return bool(found) and all(isinstance(found.get(k, {}), dict) for k in ("env", "hooks"))


def claude_is_on(folder: Path) -> bool:
    env = _load(folder / SETTINGS).get("env")
    return isinstance(env, dict) and _ours(env.get("ANTHROPIC_BASE_URL"))


def _claude_goes_to(folder: Path) -> str:
    """Where someone already sends Claude Code, such as their company's own proxy."""
    places = [folder / SETTINGS, folder / ".claude/settings.json"]
    places.append(Path.home() / ".claude/settings.json")
    found = [_load(place).get("env") for place in places]
    found.append(dict(os.environ))
    addresses = [env.get("ANTHROPIC_BASE_URL") for env in found if isinstance(env, dict)]
    return next((str(a) for a in addresses if a), "")


def _claude_on(folder: Path) -> None:
    _claude_off(folder)
    settings = _load(folder / SETTINGS)
    headers = f"x-kavach-project: {quote(str(folder), safe='/: ')}"
    if own := settings.get("env", {}).get("ANTHROPIC_CUSTOM_HEADERS"):
        headers = f"{own}\n{headers}"
    keys = Keys(launch.HOME / "keys.json")
    if keys.all():  # once there is one key, every request needs one
        headers += f"\nx-kavach-key: {keys.add(f'{folder.name} {secrets.token_hex(3)}')}"
    env = {"ANTHROPIC_BASE_URL": launch.ADDRESS, "ANTHROPIC_CUSTOM_HEADERS": headers}
    settings["env"] = {**settings.get("env", {}), **env}
    hooks = _without_hook(settings.get("hooks", {}))
    hooks["SessionStart"] = [*hooks.get("SessionStart", []), {"hooks": [_hook()]}]
    settings["hooks"] = hooks
    _save(folder / SETTINGS, settings)
    _keep_here(folder, SETTINGS)


def _keep_here(folder: Path, file: Path) -> None:
    """The file is about this computer, so it shouldn't reach anybody else's."""
    exclude = folder / ".git/info/exclude"
    if exclude.parent.is_dir():
        listed = exclude.read_text("utf-8") if exclude.exists() else ""
        if file.as_posix() not in listed.splitlines():
            end = "" if not listed or listed.endswith("\n") else "\n"
            exclude.write_text(f"{listed}{end}{file.as_posix()}\n", encoding="utf-8")


def _claude_off(folder: Path) -> bool:
    file = folder / SETTINGS
    settings = _load(file)
    if not claude_is_on(folder):
        return False
    env = settings["env"]
    del env["ANTHROPIC_BASE_URL"]
    headers = env.pop("ANTHROPIC_CUSTOM_HEADERS", "")
    if key := re.search(r"x-kavach-key: (\S+)", headers):
        keys = Keys(launch.HOME / "keys.json")
        if name := keys.owner(key[1]):
            keys.remove(name)
    own = [line for line in headers.splitlines() if not line.startswith("x-kavach-")]
    if own:
        env["ANTHROPIC_CUSTOM_HEADERS"] = "\n".join(own)
    settings["hooks"] = _without_hook(settings.get("hooks", {}))
    settings = {k: value for k, value in settings.items() if value or k not in ("env", "hooks")}
    _save_or_remove(file, settings)
    return True


def _save_or_remove(file: Path, found: dict) -> None:
    if found:
        _save(file, found)
        return
    file.unlink()
    with contextlib.suppress(OSError):  # only when nothing else is in there
        file.parent.rmdir()


# Cursor


def _cursors() -> list[int]:
    """The main version of each Cursor on this computer. 0 is one that doesn't say."""
    places = [
        Path("/Applications/Cursor.app/Contents/Resources/app"),
        Path.home() / "Applications/Cursor.app/Contents/Resources/app",
        Path("/usr/share/cursor/resources/app"),
        Path("/opt/Cursor/resources/app"),
    ]
    for name in ("LOCALAPPDATA", "ProgramFiles"):
        if base := os.environ.get(name):
            inner = "Programs/cursor" if name == "LOCALAPPDATA" else "cursor"
            places.append(Path(base) / inner / "resources/app")
    found = []
    if program := shutil.which("cursor"):
        places.append(Path(program).resolve().parent.parent)
    for place in {p for p in places if p.is_dir()}:
        major = re.match(r"\d+", str(_load(place / "package.json").get("version", "")))
        found.append(int(major[0]) if major else 0)
    return found or ([0] if program else [])


def _asks() -> dict:
    # PowerShell only starts a quoted program after an &.
    call = "& " if os.name == "nt" else ""
    python, asks = sys.executable, Path(__file__).with_name("cursor.py")
    # -I and -S skip what this small file doesn't need, so each step waits less.
    command = f'{call}"{python}" -I -S "{asks}"'.replace("\\", "/")
    return {"command": command, "timeout": 290, "failClosed": True}


def _steps(versions: list[int]) -> dict[str, dict]:
    """The moments Cursor asks at. An older Cursor drops the whole file for one it doesn't know."""
    steps = {n: _asks() for n in ("beforeShellExecution", "beforeMCPExecution", "beforeReadFile")}
    if versions and min(versions) >= 3:
        edits = "Write|StrReplace|EditNotebook|ApplyPatch|Delete"
        steps["preToolUse"] = {**_asks(), "matcher": f"^({edits})$"}
        steps["postToolUse"] = {**_asks(), "matcher": "^MCP:", "failClosed": False}
    return steps


def _without_asking(hooks: dict) -> dict:
    left = {
        name: [h for h in listed if ASK not in str(h.get("command", ""))]
        for name, listed in hooks.items()
    }
    return {name: listed for name, listed in left.items() if listed}


def _cursor_readable(folder: Path) -> bool:
    file = folder / CURSOR
    if not file.exists():
        return True
    hooks = _load(file).get("hooks")
    return isinstance(hooks, dict) and all(
        isinstance(listed, list) and all(isinstance(h, dict) for h in listed)
        for listed in hooks.values()
    )


def cursor_is_on(folder: Path) -> bool:
    if not _cursor_readable(folder):
        return False
    hooks = _load(folder / CURSOR).get("hooks", {})
    return any(ASK in str(h.get("command", "")) for h in hooks.get("beforeShellExecution", []))


def _cursor_on(folder: Path) -> None:
    before = _load(folder / CURSOR)
    hooks = _without_asking(before.get("hooks", {}))
    for name, ours in _steps(_cursors()).items():
        hooks[name] = [ours, *hooks.get(name, [])]  # the old Cursor stops at the first answer
    _save(folder / CURSOR, {"version": 1, **before, "hooks": hooks})
    _keep_here(folder, CURSOR)


def _cursor_off(folder: Path) -> bool:
    if not cursor_is_on(folder):
        return False
    before = _load(folder / CURSOR)
    hooks = _without_asking(before["hooks"])
    _save_or_remove(folder / CURSOR, {**before, "hooks": hooks} if hooks else {})
    return True


# The app


def _python() -> str:
    """How a script can call Kavach. The usual word, so that the line means the same elsewhere."""
    for name in ("python", "python3"):
        if program := shutil.which(name):
            asked = [program, "-c", "import kavach"]
            if subprocess.run(asked, capture_output=True, cwd=Path.home()).returncode == 0:
                return name
    # Windows takes the quotes off a line that starts with one, and then can't find the program.
    call = "call " if os.name == "nt" else ""
    return f'{call}"{sys.executable}"'.replace("\\", "/")


def _scripts(folder: Path) -> dict[str, str]:
    scripts = _load(folder / "package.json").get("scripts")
    return scripts if isinstance(scripts, dict) else {}


def script_of(folder: Path) -> str:
    """The script that starts the app while someone works on it. Never `start`: hosts run that."""
    return "dev" if isinstance(_scripts(folder).get("dev"), str) else ""


def app_is_on(folder: Path) -> bool:
    return any(name.endswith(SPARE) for name in _scripts(folder)) or bool(remembered(folder))


def covers(finding, files: dict[str, str]) -> bool:
    """Whether a call that the scanner sees going straight to a provider really goes to Kavach."""
    if finding.rule != "KV-SCAN-03" or not finding.line:
        return False
    line = files[finding.path].splitlines()[finding.line - 1]
    return not launch._ELSEWHERE.search(line)


def _runner(folder: Path) -> str:
    for lock, name in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lock", "bun")):
        if (folder / lock).exists():
            return name
    return "npm"


def _swap(folder: Path, old: str, new: str) -> None:
    """Changes one place and leaves the rest of the file as its owner wrote it."""
    file = folder / "package.json"
    with file.open(encoding="utf-8", newline="") as opened:
        text = opened.read()
    if text.count(old) != 1:
        raise SystemExit("Kavach can't tell where to change package.json, so it left it alone.")
    text = text.replace(old, new)
    json.loads(text)
    with file.open("w", encoding="utf-8", newline="") as opened:
        opened.write(text)


def _line(folder: Path, name: str) -> tuple[str, str, str]:
    """A script as it stands in the file: all of it, the space before it, and its command."""
    with (folder / "package.json").open(encoding="utf-8", newline="") as opened:
        text = opened.read()
    start = re.search(r'"scripts"\s*:\s*\{', text)
    pattern = rf'(\s*)"{re.escape(name)}"\s*:\s*("(?:[^"\\]|\\.)*")'
    found = re.compile(pattern).search(text, start.end()) if start else None
    if not found:
        raise SystemExit("Kavach can't read the scripts in package.json, so it left it alone.")
    return found[0], found[1], found[2]


def _script_on(folder: Path) -> None:
    name = script_of(folder)
    line, space, command = _line(folder, name)
    runner = _runner(folder)
    last = " --" if runner == "npm" else ""  # so that what you add to the command still arrives
    ours = json.dumps(f"{_python()} -m kavach run {runner} run {name}{SPARE}{last}")
    _swap(folder, line, f'{space}"{name}": {ours},{space or " "}"{name}{SPARE}": {command}')


def _script_off(folder: Path) -> bool:
    spare = next((name for name in _scripts(folder) if name.endswith(SPARE)), "")
    if not spare:
        return False
    name = spare.removesuffix(SPARE)
    line, _, command = _line(folder, spare)
    guarded, space, _ = _line(folder, name) if name in _scripts(folder) else ("", "", "")
    if " -m kavach run " in guarded:
        _swap(folder, f"{guarded},{line}", f'{space}"{name}": {command}')
    return True


def _starter(folder: Path) -> list[str]:
    """What usually starts this Python app."""
    for pattern, says, command in STARTERS:
        files = sorted(folder.glob(pattern), key=lambda f: (f.name not in FIRST, f.name))
        for file in files:
            hit = re.search(says, file.read_text("utf-8", errors="ignore"), re.M)
            if hit:
                found = hit[1] if hit.re.groups else ""
                words = {"file": file.name, "module": file.stem, "found": found}
                return [part.format(**words) for part in command]
    return []


# All of it


@dataclass
class Plan:
    """What would change, before anything does."""

    folder: Path
    claude: bool = False
    cursor: bool = False
    script: str = ""
    command: list[str] = field(default_factory=list)
    team: bool = False
    notes: list[str] = field(default_factory=list)

    @property
    def empty(self) -> bool:
        return not (self.claude or self.cursor or self.script or self.command or self.team)


def plan(folder: Path, team: bool = False) -> Plan:
    from .find import uses

    made = Plan(folder, team=team)
    if shutil.which("claude"):
        fine = _readable(folder / SETTINGS)
        address = _claude_goes_to(folder) if fine else ""
        if not fine:
            made.notes.append(f"Kavach can't read {SETTINGS.as_posix()}, so it left it alone.")
        elif address and not _ours(address):
            made.notes.append(
                f"Claude Code already goes through {address}, so Kavach left it alone. To use "
                "both, start it with: kavach claude"
            )
        else:
            made.claude = True
    if versions := _cursors():
        if _cursor_readable(folder):
            made.cursor = True
            if min(versions) < 3:
                made.notes.append(
                    "You have an old Cursor. From version 3 on, Kavach also sees its edits."
                )
        else:
            made.notes.append(f"Kavach can't read {CURSOR.as_posix()}, so it left it alone.")
    if shutil.which("codex"):
        made.notes.append("Codex has no such setting for a folder. Start it with: kavach codex")
    files = read_project(folder)
    if uses(files):
        if name := script_of(folder):
            made.script = name
        else:
            made.command = launch._usual_command(folder) or _starter(folder)
        if not made.script and not made.command:
            made.notes.append("To guard your app, put kavach run before what starts it.")
    else:
        made.notes.append("Kavach saw no AI app here. If there is one, start it with: kavach run")
    for path, (_, line, detail) in list(browser.check(files))[:3]:
        made.notes.append(f"Fix this first. {path}:{line}: {detail}. Kavach can't guard that.")
    if keys := loose(folder):
        made.notes.append(f"Your real key is in {keys[0]}. To put it out of reach: kavach lock")
    return made


def _tell(made: Plan) -> None:
    rows = []
    if made.claude:
        rows.append(("Claude Code", "guarded here, also when you just type claude"))
    if made.cursor:
        rows.append(("Cursor", "asks Kavach before it runs, opens or changes something risky"))
    if made.script:
        rows.append(("Your app", f"guarded when you type {_runner(made.folder)} run {made.script}"))
    if made.command:
        rows.append(("Your app", f"guarded when you type kavach run ({' '.join(made.command)})"))
    if made.team:
        rows.append(("Your team", "policy.yaml holds the rules, and GitHub checks every change"))
    print(f"\nKavach for {made.folder.name}\n")
    for name, what in rows:
        print(f"  {name:<13}{what}")
    if files := _changes(made):
        print("\nThe files it changes:\n")
        for name, what in files:
            print(f"  {name:<30}{what}")
    print()


def _changes(made: Plan) -> list[tuple[str, str]]:
    """Every file, and who else sees it. A yes to something unnamed isn't one."""
    files = []
    if made.claude:
        files.append((SETTINGS.as_posix(), "only on this computer, git skips it"))
    if made.cursor:
        files.append((CURSOR.as_posix(), "only on this computer, git skips it"))
    if made.script:
        spare = f"{_runner(made.folder)} run {made.script}{SPARE}"
        files.append(("package.json", f"shared. Without Kavach, people use: {spare}"))
    if made.team:
        files += [("policy.yaml", "new, shared"), (WORKFLOW.as_posix(), "new, shared")]
    return files


def _team(folder: Path) -> None:
    here = Path(__file__).parent
    for name, place in (("team.yaml", Path("policy.yaml")), ("workflow.yaml", WORKFLOW)):
        file = folder / place
        if file.exists():
            print(f"{place.as_posix()} is already there, so it stays as it is.")
            continue
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text((here / name).read_text("utf-8"), encoding="utf-8")


def _agreed(question: str, sure: bool) -> bool:
    if sure:
        return True
    try:
        said = input(f"{question} [Y/n] ") if sys.stdin.isatty() else None
    except EOFError:
        said = None
    if said is None:
        print("Nothing changed yet. To go ahead without a question, add --yes")
        return False
    return said.strip().lower() in ("", "y", "yes")


def on(args) -> int:
    folder = Path(args.path).resolve()
    if not folder.is_dir() or folder in (Path.home(), Path(folder.anchor)):
        print("Go to your project's folder first, then run: kavach on")
        return 1
    made = plan(folder, args.team)
    if made.empty:
        print(f"Kavach found no Claude Code, no Cursor and no AI app in {folder}.")
        for note in made.notes:
            print(f"- {note}")
        print("Go to your project's folder first, then run: kavach on")
        return 1
    _tell(made)
    if not _agreed("Turn it on?", args.yes):
        return 2
    if made.claude:
        _claude_on(folder)
    if made.cursor:
        _cursor_on(folder)
    if made.script and not app_is_on(folder):
        _script_on(folder)
    if made.team:
        _team(folder)
    everything = known()
    saved = {
        "claude": made.claude,
        "cursor": made.cursor,
        "script": made.script,
        "command": made.command,
    }
    everything[str(folder)] = saved
    _save(launch.HOME / "on.json", everything)
    print("Kavach is on. It starts by itself from now on, and asks you in your browser.")
    if made.claude:
        print("- If Claude Code is open, close it and open it again. It's guarded from then on.")
    if made.script or made.command:
        print(f"- Your app is guarded on this computer. For one that's online: {ONLINE}")
    for note in made.notes:
        print(f"- {note}")
    print(f"\nSee it work, in 10 seconds: {launch.me()} try")
    print(f"Turn it off here:           {launch.me()} off")
    return 0


def off(args) -> int:
    folder = Path(args.path).resolve()
    everything = known()
    was = everything.pop(str(folder), None)
    done = [_claude_off(folder), _cursor_off(folder), _script_off(folder)]
    if was is None and not any(done):
        print(f"Kavach isn't on in {folder.name}.")
        return 0
    _save(launch.HOME / "on.json", everything)
    print(f"Kavach is off in {folder.name}. It took its changes out of your files.")
    if was and was.get("claude"):
        print("If Claude Code is open, close it and open it again.")
    if (folder / WORKFLOW).exists():
        print(f"Your team's files stay: policy.yaml and {WORKFLOW.as_posix()}.")
    return 0


def uninstall(args) -> int:
    """Everything `on` and `lock` did, taken back everywhere. Removing only the program would
    leave Claude Code and Cursor waiting for something that never answers."""
    from .locked import unlock

    places = [Path(name) for name in known()]
    print("This switches Kavach off everywhere, puts your keys back and stops it.")
    for folder in places:
        print(f"  {folder}")
    if not _agreed("Go ahead?", args.yes):
        return 2
    for folder in places:
        if not folder.is_dir():
            print(f"{folder} isn't there any more, so nothing was changed in it.")
            continue
        for step in (_claude_off, _cursor_off, _script_off):
            try:
                step(folder)
            except SystemExit as problem:  # one odd file must not leave the others switched on
                print(f"{folder}: {problem}")
        unlock(launch.HOME, folder)
    _save(launch.HOME / "on.json", {})
    launch.stop()
    if left := still_locked(launch.HOME):
        print(f"A key that kavach lock moved is still in {launch.HOME / 'locked.json'},")
        print(f"for: {', '.join(left)}. In that project's folder, run: {launch.me()} unlock")
        return 1
    print("\nNow remove the program: python -m pip uninstall kavach")
    print(f"Your rules and the log are still in {launch.HOME}. Delete that folder if you like.")
    return 0


def projects(home: Path | None = None) -> list[dict]:
    """What the window shows. It looks again, because a project can change by itself."""
    found = []
    for name, was in known(home).items():
        folder = Path(name)
        if folder.is_dir():
            claude, app = claude_is_on(folder), bool(was.get("script") or was.get("command"))
            cursor = cursor_is_on(folder)
            safe = (claude or not was.get("claude")) and (cursor or not was.get("cursor"))
            safe = safe and (not app or app_is_on(folder))
            on = {"claude": claude, "cursor": cursor, "app": app}
            found.append({"folder": name, **on, "whole": safe})
    return found


def status(args) -> int:
    listed = projects()
    if not listed:
        print("Kavach isn't on anywhere yet. In your project's folder, run: kavach on")
    for one in listed:
        names = {"claude": "Claude Code", "cursor": "Cursor", "app": "your app"}
        guards = [name for key, name in names.items() if one[key]]
        state = f"on, guards {' and '.join(guards)}"
        if not one["whole"]:
            state = "something was changed there, so it isn't fully guarded. Run kavach on again"
        print(f"{one['folder']}: {state}")
    return 0


def up(args) -> int:
    """Claude Code runs this first. Anything printed there reaches the model, so nothing is."""
    with contextlib.redirect_stdout(sys.stderr):
        if launch.start() and not os.environ.get("CI"):
            launch._call("/api/open", "POST")
    return 0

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
from .locked import loose
from .scan import browser, read_project

SETTINGS = Path(".claude/settings.local.json")
WORKFLOW = Path(".github/workflows/kavach.yml")
UP = "-m kavach up"
SPARE = ":unguarded"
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
    return isinstance(address, str) and address.rstrip("/") == launch.ADDRESS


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
    # The file is about this computer, so it shouldn't reach anybody else's.
    exclude = folder / ".git/info/exclude"
    if exclude.parent.is_dir():
        listed = exclude.read_text("utf-8") if exclude.exists() else ""
        if SETTINGS.as_posix() not in listed:
            end = "" if not listed or listed.endswith("\n") else "\n"
            exclude.write_text(f"{listed}{end}{SETTINGS.as_posix()}\n", encoding="utf-8")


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
    if settings:
        _save(file, settings)
    else:
        file.unlink()
        with contextlib.suppress(OSError):  # only when nothing else is in there
            file.parent.rmdir()
    return True


# The app


def _python() -> str:
    """How a script can call Kavach. The usual word, so that the line means the same elsewhere."""
    for name in ("python", "python3"):
        if program := shutil.which(name):
            asked = [program, "-c", "import kavach"]
            if subprocess.run(asked, capture_output=True, cwd=Path.home()).returncode == 0:
                return name
    return f'"{sys.executable}"'.replace("\\", "/")


def _scripts(folder: Path) -> dict[str, str]:
    scripts = _load(folder / "package.json").get("scripts")
    return scripts if isinstance(scripts, dict) else {}


def script_of(folder: Path) -> str:
    """The script that starts the app while someone works on it. Never `start`: hosts run that."""
    return "dev" if isinstance(_scripts(folder).get("dev"), str) else ""


def app_is_on(folder: Path) -> bool:
    return any(name.endswith(SPARE) for name in _scripts(folder)) or bool(remembered(folder))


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
    script: str = ""
    command: list[str] = field(default_factory=list)
    team: bool = False
    notes: list[str] = field(default_factory=list)

    @property
    def empty(self) -> bool:
        return not (self.claude or self.script or self.command or self.team)


def plan(folder: Path, team: bool = False) -> Plan:
    from .find import uses

    made = Plan(folder, team=team)
    if shutil.which("claude"):
        fine = _readable(folder / SETTINGS)
        address = _load(folder / SETTINGS).get("env", {}).get("ANTHROPIC_BASE_URL") if fine else ""
        if not fine:
            made.notes.append(f"Kavach can't read {SETTINGS.as_posix()}, so it left it alone.")
        elif address and not _ours(address):
            made.notes.append(f"{SETTINGS.as_posix()} already sends Claude Code somewhere else.")
        else:
            made.claude = True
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
    for path, (_, line, detail) in list(browser.check(files))[:3]:
        made.notes.append(f"Fix this first. {path}:{line}: {detail}. Kavach can't guard that.")
    if keys := loose(folder):
        made.notes.append(f"Your real key is in {keys[0]}. To put it out of reach: kavach lock")
    return made


def _tell(made: Plan) -> None:
    rows = []
    if made.claude:
        rows.append(("Claude Code", "guarded here, also when you just type claude"))
    if made.script:
        rows.append(("Your app", f"guarded when you type {_runner(made.folder)} run {made.script}"))
    if made.command:
        rows.append(("Your app", f"guarded when you type kavach run ({' '.join(made.command)})"))
    if made.team:
        rows.append(("Your team", "policy.yaml holds the rules, and GitHub checks every change"))
    print(f"\nKavach for {made.folder.name}\n")
    for name, what in rows:
        print(f"  {name:<13}{what}")
    print()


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
        print(f"Kavach found no Claude Code and no AI app in {folder}.")
        for note in made.notes:
            print(f"- {note}")
        print("Go to your project's folder first, then run: kavach on")
        return 1
    _tell(made)
    if not _agreed("Turn it on?", args.yes):
        return 2
    if made.claude:
        _claude_on(folder)
    if made.script and not app_is_on(folder):
        _script_on(folder)
    if made.team:
        _team(folder)
    everything = known()
    saved = {"claude": made.claude, "script": made.script, "command": made.command}
    everything[str(folder)] = saved
    _save(launch.HOME / "on.json", everything)
    print("Kavach is on. It starts by itself from now on, and asks you in your browser.")
    for note in made.notes:
        print(f"- {note}")
    print("\nSee what it does: kavach        Turn it off here: kavach off")
    return 0


def off(args) -> int:
    folder = Path(args.path).resolve()
    everything = known()
    was = everything.pop(str(folder), None)
    done = [_claude_off(folder), _script_off(folder)]
    if was is None and not any(done):
        print(f"Kavach isn't on in {folder.name}.")
        return 0
    _save(launch.HOME / "on.json", everything)
    print(f"Kavach is off in {folder.name}. It took its changes out of your files.")
    if was and was.get("claude"):
        print("Restart Claude Code if it is open.")
    return 0


def projects(home: Path | None = None) -> list[dict]:
    """What the window shows. It looks again, because a project can change by itself."""
    found = []
    for name, was in known(home).items():
        folder = Path(name)
        if folder.is_dir():
            claude, app = claude_is_on(folder), bool(was.get("script") or was.get("command"))
            safe = (claude or not was.get("claude")) and (not app or app_is_on(folder))
            found.append({"folder": name, "claude": claude, "app": app, "whole": safe})
    return found


def status(args) -> int:
    listed = projects()
    if not listed:
        print("Kavach isn't on anywhere yet. In your project's folder, run: kavach on")
    for one in listed:
        guards = [
            name for name, on in (("Claude Code", one["claude"]), ("your app", one["app"])) if on
        ]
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

"""`kavach on`: guards a project from now on, whatever its owner types later.

A guard that has to be remembered is forgotten within a week. So this puts Kavach where a project
already looks: in Claude Code's settings for this folder, in Cursor's hooks, and in the script that
starts the app. `kavach off` puts everything back.
"""

import contextlib
import os
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path

from .. import launch
from ..files import read_json, save_json
from ..locked import loose, still_locked
from ..scan import browser, read_project
from . import claude, cursor, script

WORKFLOW = Path(".github/workflows/kavach.yml")
ONLINE = "https://tushar-exists.github.io/Kavach/#docs/online"


def known(home: Path | None = None) -> dict[str, dict]:
    """The projects that are switched on, by folder."""
    return read_json((home or launch.HOME) / "on.json")


def remembered(folder: Path) -> list[str]:
    """What starts the app in this folder, for `kavach run` without anything after it."""
    return known().get(str(folder), {}).get("command", [])


def app_is_on(folder: Path) -> bool:
    return script.has_spare(folder) or bool(remembered(folder))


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


def _unread(file: Path) -> str:
    return f"Kavach can't read {file.as_posix()}, so it left it alone."


def plan(folder: Path, team: bool = False) -> Plan:
    from ..find import uses

    made = Plan(folder, team=team)
    if shutil.which("claude"):
        fine = claude.readable(folder / claude.SETTINGS)
        address = claude.goes_to(folder) if fine else ""
        if not fine:
            made.notes.append(_unread(claude.SETTINGS))
        elif address and not claude.ours(address):
            made.notes.append(
                f"Claude Code already goes through {address}, so Kavach left it alone. To use "
                "both, start it with: kavach claude"
            )
        else:
            made.claude = True
    if versions := cursor.versions():
        if cursor.readable(folder):
            made.cursor = True
            if min(versions) < 3:
                made.notes.append(
                    "You have an old Cursor. From version 3 on, Kavach also sees its edits."
                )
        else:
            made.notes.append(_unread(cursor.HOOKS))
    if shutil.which("codex"):
        made.notes.append("Codex has no such setting for a folder. Start it with: kavach codex")
    files = read_project(folder)
    if uses(files):
        if name := script.script_of(folder):
            made.script = name
        else:
            made.command = launch.usual_command(folder) or script.starter_of(folder)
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
        start = f"{script.runner_of(made.folder)} run {made.script}"
        rows.append(("Your app", f"guarded when you type {start}"))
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
        files.append((claude.SETTINGS.as_posix(), "only on this computer, git skips it"))
    if made.cursor:
        files.append((cursor.HOOKS.as_posix(), "only on this computer, git skips it"))
    if made.script:
        spare = f"{script.runner_of(made.folder)} run {made.script}{script.SPARE}"
        files.append(("package.json", f"shared. Without Kavach, people use: {spare}"))
    if made.team:
        files += [("policy.yaml", "new, shared"), (WORKFLOW.as_posix(), "new, shared")]
    return files


def _team(folder: Path) -> None:
    here = Path(__file__).parents[1]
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
        claude.on(folder)
    if made.cursor:
        cursor.on(folder)
    if made.script and not app_is_on(folder):
        script.on(folder)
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
    save_json(launch.HOME / "on.json", everything)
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
    done = [claude.off(folder), cursor.off(folder), script.off(folder)]
    if was is None and not any(done):
        print(f"Kavach isn't on in {folder.name}.")
        return 0
    save_json(launch.HOME / "on.json", everything)
    print(f"Kavach is off in {folder.name}. It took its changes out of your files.")
    if was and was.get("claude"):
        print("If Claude Code is open, close it and open it again.")
    if (folder / WORKFLOW).exists():
        print(f"Your team's files stay: policy.yaml and {WORKFLOW.as_posix()}.")
    return 0


def uninstall(args) -> int:
    """Everything `on` and `lock` did, taken back everywhere. Removing only the program would
    leave Claude Code and Cursor waiting for something that never answers."""
    from ..locked import unlock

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
        for step in (claude.off, cursor.off, script.off):
            try:
                step(folder)
            except SystemExit as problem:  # one odd file must not leave the others switched on
                print(f"{folder}: {problem}")
        unlock(launch.HOME, folder)
    save_json(launch.HOME / "on.json", {})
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
            in_claude, in_cursor = claude.is_on(folder), cursor.is_on(folder)
            app = bool(was.get("script") or was.get("command"))
            safe = (in_claude or not was.get("claude")) and (in_cursor or not was.get("cursor"))
            safe = safe and (not app or app_is_on(folder))
            on = {"claude": in_claude, "cursor": in_cursor, "app": app}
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

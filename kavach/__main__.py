import argparse
import os
import sys
from difflib import get_close_matches
from pathlib import Path

from . import find, launch, locked, switch, testing, tryout, update
from .audit import verify
from .classifier import screen
from .connect import AGENTS, steps
from .keys import GIVEN, Keys
from .pii import Vault
from .policy import Policy, load_policy
from .switch import script

FORMATS = ["text", "json", "sarif", "html", "cyclonedx"]


def serve(args) -> int:
    import uvicorn

    if args.host not in ("127.0.0.1", "localhost", "::1") and not Keys(args.keys).needed():
        print(f"Anyone who finds this address can use it. To stop that, set {GIVEN}.")
    uvicorn.run("kavach.server:app_from_env", factory=True, host=args.host, port=args.port)
    return 0


def connect(args) -> int:
    name = args.name or args.agent
    try:
        key = Keys(args.keys).add(name)
    except ValueError as error:
        print(f"{error} Pick another with --name, or remove it: kavach keys --remove {name}")
        return 1
    print(f"New key for {name}. It is shown once: {key}\n")
    print(steps(args.agent, args.url, key, windows=os.name == "nt"))
    print("Start the gateway if it isn't running: python -m kavach serve")
    return 0


def keys(args) -> int:
    store = Keys(args.keys)
    if args.remove:
        found = store.remove(args.remove)
        print(f"Removed {args.remove}." if found else f"No key called {args.remove}.")
        return not found
    for key in store.all().values():
        print(f"{key['name']}  made {key['created']}")
    return 0


def check(args) -> int:
    policy = load_policy(args.policy) if Path(args.policy).exists() else Policy(name="no policy")
    for finding in screen(args.text, policy.attack_threshold):
        rule = policy.rule_for(finding.check)
        if rule:
            matched = ", ".join(finding.evidence)
            print(f"{rule.action}  {rule.id}  {finding.check}  matched: {matched}")
    print("model sees:", Vault(policy.personal_data.mask).mask(args.text))
    return 0


_FOR_A_RELEASE = {"KV-SCAN-11", "KV-SCAN-12"}


def scan(args) -> int:
    from .scan import output, read_project
    from .scan import scan as run

    root = Path(args.path)
    own = root / "policy.yaml"
    files = read_project(root)
    if not files and args.format == "text":
        print("There's nothing to check here. Go to your project's folder first.")
        return 0
    plain = Policy(name="no policy")  # someone's first scan shouldn't need a file
    ruled = args.policy or own.exists()
    report = run(files, load_policy(args.policy or own) if ruled else plain)
    later = [f for f in report.findings if f.rule in _FOR_A_RELEASE]
    if not ruled and args.format == "text":  # a first look is about what's wrong in the code
        report.findings = [f for f in report.findings if f not in later]
        if switch.app_is_on(root.resolve()):  # these calls do go through Kavach
            report.findings = [f for f in report.findings if not script.covers(f, files)]
    if args.packages:
        from .scan.online import known_holes

        try:
            print(f"Looked up {known_holes(files, report)} packages at osv.dev.", file=sys.stderr)
        except (OSError, ValueError):
            print("Couldn't reach osv.dev, so packages weren't checked.", file=sys.stderr)
    text = {
        "text": lambda: output.as_text(report, args.all),
        "json": lambda: output.as_json(report),
        "sarif": lambda: output.as_sarif(report),
        "cyclonedx": lambda: output.as_cyclonedx(files, report, root.resolve().name),
        "html": lambda: output.as_html(report, root.resolve().name),
    }[args.format]()
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
        print(output.as_text(report, args.all))
    else:
        print(text)
    if not ruled and args.format == "text" and later:
        print("Before a release you'll also want tests of its answers and automatic checks:")
        print("kavach on --team")
    return bool(report.blocking) and not args.report_only


def report(args) -> int:
    from . import record

    root = Path(args.path)
    own = root / "policy.yaml"
    policy = load_policy(own) if own.exists() else Policy(name="no policy")
    seen = record.look(root, launch.HOME, policy)
    Path(args.output).write_text(seen["html"], encoding="utf-8")
    print(f"Wrote {args.output}.")
    if seen["open"]:
        print("Still open: " + "; ".join(seen["open"]) + ".")
    print("To answer the questions and sign, open the Project page: kavach")
    return 0


def tools(args) -> int:
    from .scan import draft, read_project
    from .scan import scan as run

    found = run(read_project(Path(args.path)), Policy(name="tools")).tools
    print(draft.as_yaml(found) if found else "No tools found.")
    return 0


def verify_log(args) -> int:
    if not Path(args.path).is_file():
        print(f"There's no file {args.path}. Yours is {launch.HOME / 'audit.jsonl'}")
        return 2
    broken = verify(args.path)
    print("intact" if broken is None else f"broken at line {broken}")
    return broken is not None


ABOUT = """\
Start here, in your project's folder:
  kavach on          guard this project from now on: Claude Code, Cursor and your AI app
  kavach try         see it work, with a made-up example
  kavach             open the window: what your AI did, and your rules
  kavach off         take it back here

When you want more:
  kavach scan        check your code
  kavach test URL    try your running AI app: tricks, honesty, fairness, speed
  kavach lock        put your model key where no script can use it
  kavach status      where Kavach is on
  kavach find PATH   which AI on this computer isn't guarded yet
  kavach update      get the newest Kavach
  kavach uninstall   take it back everywhere, before you remove it

For a team:
  kavach on --team   shared rules, and a check on every pull request
  kavach serve       one guarded address for all your apps
  kavach report      one report for reviewers: code, running app, people, laws

Help and all commands: https://tushar-exists.github.io/Kavach/#docs"""
# Words people try first.
MEANT = {"protect": "on", "enable": "on", "init": "on", "setup": "on", "start": "on"}
MEANT |= {"disable": "off", "remove": "uninstall", "demo": "try", "help": "--help"}


def main() -> int:
    given = [MEANT.get(word, word) if at == 0 else word for at, word in enumerate(sys.argv[1:])]
    if not given:
        return launch.open_app()
    if given[0] in launch.AGENTS:  # everything after the name is the agent's own
        return launch.run(given[0], given[1:])
    if given[0] == "run":
        return launch.protect(given[1:])
    parser = argparse.ArgumentParser(
        prog="kavach",
        usage="kavach [command]",
        epilog=ABOUT,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        add_help=False,
    )
    parser.add_argument("-h", "--help", action="help", help=argparse.SUPPRESS)
    commands = parser.add_subparsers(required=True, help=argparse.SUPPRESS)

    def command(name: str, run, about: str) -> argparse.ArgumentParser:
        added = commands.add_parser(name, description=about)
        added.set_defaults(run=run)
        return added

    for name, act, about in (
        ("on", switch.on, "guard this project from now on"),
        ("off", switch.off, "take back what kavach on did"),
    ):
        turning = command(name, act, about)
        turning.add_argument("path", nargs="?", default=".")
        if name == "on":
            turning.add_argument("--yes", action="store_true", help="don't ask first")
            turning.add_argument(
                "--team", action="store_true", help="add shared rules and a GitHub check"
            )
    command("try", tryout.main, "see it work, with a made-up example")
    leaving = command("uninstall", switch.uninstall, "take Kavach back everywhere")
    leaving.add_argument("--yes", action="store_true", help="don't ask first")
    command("status", switch.status, "where Kavach is on")
    command("up", switch.up, "start Kavach if it isn't running")
    command("stop", launch.stop, "stop Kavach")
    command("update", update.main, "get the newest Kavach")
    command("lock", locked.main, "move your model key out of .env").set_defaults(back=False)
    command("unlock", locked.main, "put your model key back into .env").set_defaults(back=True)

    scanning = command("scan", scan, "check a project against a policy before release")
    scanning.add_argument("path", nargs="?", default=".")
    scanning.add_argument("--policy", help="defaults to policy.yaml inside the project")
    scanning.add_argument("--format", choices=FORMATS, default="text")
    scanning.add_argument("--output", help="write the report here and print a summary")
    scanning.add_argument("--all", action="store_true", help="show the smaller points too")
    scanning.add_argument(
        "--packages", action="store_true", help="look up known holes at osv.dev, by package name"
    )
    scanning.add_argument("--report-only", action="store_true", help="always exit with 0")

    trying = command("test", testing.main, "try your own running AI app and see what to fix")
    trying.add_argument("url", help="such as http://localhost:8000/chat")
    trying.add_argument("--all", action="store_true", help="show the tests that went well too")
    trying.add_argument("--secret", default="", help="a line from its hidden instructions")
    trying.add_argument("--answers", default="", metavar="CSV", help="question,answer lines")
    trying.add_argument("--header", action="append", default=[], help='"Name: value"')
    trying.add_argument(
        "--other",
        action="append",
        default=[],
        help="a second login, to see if one can read the other",
    )
    trying.add_argument("--field", default="", help="what your app calls the text")
    trying.add_argument("--model", default="", help="for an OpenAI-style /chat/completions")
    trying.add_argument("--mine", metavar="HOST", help="a test server that you may test")

    reporting = command("report", report, "write one report about this project")
    reporting.add_argument("path", nargs="?", default=".")
    reporting.add_argument("--output", default="kavach-report.html")

    finding = command("find", find.main, "see which AI on this computer runs without Kavach")
    finding.add_argument("path", nargs="?", default=".")

    drafting = command("tools", tools, "list what an agent can do and draft rules for it")
    drafting.add_argument("path", nargs="?", default=".")

    serving = command("serve", serve, "run the gateway")
    serving.add_argument("--host", default="127.0.0.1")
    serving.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8787")))
    store = os.environ.get("KAVACH_KEYS", "data/keys.json")
    serving.add_argument("--keys", default=store, help=argparse.SUPPRESS)

    connecting = command("connect", connect, "make a key for an agent and show how to use it")
    connecting.add_argument("agent", choices=AGENTS)
    connecting.add_argument("--name", help="who or what the key is for, shown in the log")
    connecting.add_argument("--url", default="http://localhost:8787", help="where the gateway is")
    connecting.add_argument("--keys", default=store, help=argparse.SUPPRESS)

    listing = command("keys", keys, "list the keys, or remove one")
    listing.add_argument("--remove", metavar="NAME")
    listing.add_argument("--keys", default=store, help=argparse.SUPPRESS)

    checking = command("check", check, "check one message")
    checking.add_argument("text")
    checking.add_argument("--policy", default="policy.yaml")

    command("verify", verify_log, "check that an audit log is intact").add_argument("path")
    if not given[0].startswith("-") and given[0] not in commands.choices:
        near = get_close_matches(given[0], commands.choices, 1)
        print(
            f"There's no kavach {given[0]}." + (f" Did you mean kavach {near[0]}?" if near else "")
        )
        print("To guard this project, run: kavach on. For everything else: kavach help")
        return 2
    args = parser.parse_args(given)
    return int(args.run(args))


if __name__ == "__main__":
    raise SystemExit(main())

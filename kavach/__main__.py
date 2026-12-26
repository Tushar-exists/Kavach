import argparse
from pathlib import Path

from .audit import verify
from .classifier import screen
from .pii import Vault
from .policy import Policy, load_policy


def serve(args) -> int:
    import uvicorn

    uvicorn.run("kavach.server:app_from_env", factory=True, host=args.host, port=args.port)
    return 0


def check(args) -> int:
    policy = load_policy(args.policy)
    for finding in screen(args.text, policy.attack_threshold):
        rule = policy.rule_for(finding.check)
        if rule:
            matched = ", ".join(finding.evidence)
            print(f"{rule.action}  {rule.id}  {finding.check}  matched: {matched}")
    print("model sees:", Vault(policy.personal_data.mask).mask(args.text))
    return 0


def scan(args) -> int:
    from .scan import output, read_project
    from .scan import scan as run

    root = Path(args.path)
    own = root / "policy.yaml"
    report = run(read_project(root), load_policy(args.policy or own))
    text = {
        "text": lambda: output.as_text(report),
        "json": lambda: output.as_json(report),
        "sarif": lambda: output.as_sarif(report),
        "html": lambda: output.as_html(report, root.resolve().name),
    }[args.format]()
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
        print(output.as_text(report))
    else:
        print(text)
    return bool(report.blocking) and not args.report_only


def tools(args) -> int:
    from .scan import draft, read_project
    from .scan import scan as run

    found = run(read_project(Path(args.path)), Policy(name="tools")).tools
    print(draft.as_yaml(found) if found else "No tools found.")
    return 0


def verify_log(args) -> int:
    broken = verify(args.path)
    print("intact" if broken is None else f"broken at line {broken}")
    return broken is not None


def main() -> int:
    parser = argparse.ArgumentParser(prog="kavach")
    commands = parser.add_subparsers(required=True)

    def command(name: str, run, about: str) -> argparse.ArgumentParser:
        added = commands.add_parser(name, help=about)
        added.set_defaults(run=run)
        return added

    scanning = command("scan", scan, "check a project against a policy before release")
    scanning.add_argument("path", nargs="?", default=".")
    scanning.add_argument("--policy", help="defaults to policy.yaml inside the project")
    scanning.add_argument("--format", choices=["text", "json", "sarif", "html"], default="text")
    scanning.add_argument("--output", help="write the report here and print a summary")
    scanning.add_argument("--report-only", action="store_true", help="always exit with 0")

    drafting = command("tools", tools, "list what an agent can do and draft rules for it")
    drafting.add_argument("path", nargs="?", default=".")

    serving = command("serve", serve, "run the gateway")
    serving.add_argument("--host", default="127.0.0.1")
    serving.add_argument("--port", type=int, default=8787)

    checking = command("check", check, "check one message")
    checking.add_argument("text")
    checking.add_argument("--policy", default="policy.yaml")

    command("verify", verify_log, "check that an audit log is intact").add_argument("path")
    args = parser.parse_args()
    return int(args.run(args))


if __name__ == "__main__":
    raise SystemExit(main())

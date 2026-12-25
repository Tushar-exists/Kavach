import argparse

from .audit import verify
from .classifier import screen
from .pii import Vault
from .policy import load_policy


def main() -> int:
    parser = argparse.ArgumentParser(prog="kavach")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="run the proxy")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8787)
    commands.add_parser("check", help="check one message").add_argument("text")
    commands.add_parser("verify", help="check that an audit log is intact").add_argument("path")
    args = parser.parse_args()

    if args.command == "serve":
        import uvicorn

        uvicorn.run("kavach.server:app_from_env", factory=True, host=args.host, port=args.port)
    elif args.command == "check":
        policy = load_policy()
        for finding in screen(args.text, policy.attack_threshold):
            rule = policy.rule_for(finding.check)
            if rule:
                matched = ", ".join(finding.evidence)
                print(f"{rule.action}  {rule.id}  {finding.check}  matched: {matched}")
        print("model sees:", Vault(policy.personal_data.mask).mask(args.text))
    else:
        broken = verify(args.path)
        print("intact" if broken is None else f"broken at line {broken}")
        return broken is not None
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

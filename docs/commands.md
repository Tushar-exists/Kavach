# Commands and rules

## Every day

| | |
|---|---|
| `kavach on` | Guards this project from now on |
| `kavach try` | Shows you that it works, with a made-up example |
| `kavach` | Opens the window: what your AI did, your projects and your rules |
| `kavach off` | Takes it back in this project |
| `kavach status` | Lists where it's on |

## Just this once

`on` is for good, and these are for one time. Whatever you add goes to the program itself.

| | |
|---|---|
| `kavach claude` | Starts Claude Code, guarded |
| `kavach codex` | Starts Codex, guarded |
| `kavach run npm run dev` | Starts your app, guarded. Use what you usually type after `run` |

## Now and then

| | |
|---|---|
| `kavach scan` | [Checks your code](check.md) |
| `kavach test URL` | [Tries your running app](check.md#your-running-app) |
| `kavach lock` | Moves your OpenAI or Anthropic key out of `.env`, so that no script can spend it. `kavach unlock` puts it back |
| `kavach find PATH` | Lists the AI on this computer that isn't guarded yet |
| `kavach update` | Gets the newest version. It never looks by itself |
| `kavach stop` | Stops Kavach until it's needed again |
| `kavach uninstall` | Takes it back everywhere |

## For a team

| | |
|---|---|
| `kavach on --team` | Adds shared rules and a check on every pull request |
| `kavach report` | Writes one page for reviewers |
| `kavach serve` | Runs one guarded address for all your apps |
| `kavach connect app` | Makes a key for it. Also `claude` and `codex` |
| `kavach keys` | Lists the keys, or removes one |
| `kavach verify FILE` | Shows whether a log was changed |
| `kavach tools PATH` | Finds what your agent can do, and drafts rules for it |
| `kavach check "text"` | Shows what the model would see of one message |

Add `--help` to any of them.

## Rules in a file

You never need this file. The window's **Rules** page changes the same things. A project with its own `policy.yaml` uses that for `scan`, `serve` and `report`.

```yaml
name: my-shop
models:
  allow: ["gpt-5*", "claude-*"]
  deny: ["*-preview"]
custom_rules:
  - name: No promises
    phrases: [guaranteed returns]
    action: block
tools:                                       # what your app's agent may do
  default: ask                               # a tool with no rule waits for a person
  rules:
    read_*: {action: allow}
    send_email: {from_user: [to]}            # only to an address the user typed
    delete_customer: {action: deny}
frameworks: [owasp-llm]                      # also nist-ai-rmf, eu-ai-act, iso-42001, dpdp, rbi-free-ai, rbi-mrm
scan:
  fail_on: high                              # what stops a release
disclosure: "You're talking to an AI assistant."
```

## Settings

| | |
|---|---|
| `KAVACH_PORT` | Another port than 8787 |
| `KAVACH_HOME` | Another folder than `.kavach` in your home folder |
| `KAVACH_SERVER_KEY` | The key that a Kavach online asks for |
| `KAVACH_UPSTREAM` | Where `kavach serve` sends requests, if not to a made-up model |

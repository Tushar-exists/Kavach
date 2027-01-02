# What it guards, and what it doesn't

No guard stops everything. This page says plainly where Kavach stands and where it can't.

## By tool

| | Hides private details | Cuts out planted orders | Asks before harm |
|---|---|---|---|
| **Claude Code** | Yes | Yes | Yes |
| **Codex**, with `kavach codex` | Yes | Yes | Yes |
| **Cursor** | No. It asks before a file with keys is opened | From outside tools, in Cursor 3 or newer | Yes |
| **Your own AI app** | Yes | Yes | Refuses dangerous commands |
| **ChatGPT, Claude, Gemini and Copilot in the browser** | With the [extension](../extension) | No | No |
| **Windsurf, Copilot in the editor** | No | No | No |

Cursor talks to its model through its own servers, so nobody can stand between them. Kavach stands in front of each step instead.

How well each one is tested: Claude Code with the real app and a real model, on Windows. Codex with the real app and a scripted model, on Linux, so not with a model of OpenAI's. Cursor by starting the check the way Cursor does, but not yet inside Cursor. The browser extension in a real browser with the editors such sites are built on, not on the real sites.

## What it hides

API keys, access tokens, passwords in settings files, database addresses, card numbers, IBANs, US Social Security numbers, Aadhaar and PAN. In your own app also phone numbers, email addresses and one-time codes.

The model sees `<CARD_1>`. Your files and your customers still get the real value.

## What it asks before

- Deleting files for good, but not things a build makes again, such as `node_modules`
- Running a script straight from the internet
- Sending your files to another computer
- Throwing away work in git, such as a force push
- Destroying data or servers
- Changing files outside your project

## What gets past it

- **About one in four planted orders**, on a public test in 13 languages. That is why it also asks before harm.
- **A deletion written inside a Python or JavaScript file.** Kavach reads shell commands, shell scripts and the short programs that Codex writes to call its tools, not your project's own programs.
- **A password with nothing beside it that says so.** `hunter2` alone looks like a word. `password: hunter2` doesn't.
- **Pictures and sound.** They go through unchecked, and the log says so.
- **Names and street addresses.** They aren't recognised.
- **An address written in your code.** If your app calls a provider by its full address, Kavach can't get in between. It names the line for you.

So keep your agent's own questions switched on, and keep backups. The full list, with the test results, is in [Results and limits](proof.md).

## Where your data goes

Kavach runs on your computer. It has no server of its own, no account and no tracking. Your messages go where they always went, to your model's provider, minus the private details Kavach found.

Its log is in the folder `.kavach` in your home folder. It says what Kavach did, and never what was said or run.

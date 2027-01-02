# Start

Kavach stands between your AI and its model. From the moment you switch it on, it hides private details, cuts out orders that strangers planted, and asks you before anything dangerous runs.

You need Python 3.11 or newer.

## 1. Install it

```bash
pip install https://tushar-exists.github.io/Kavach/kavach-0.8.0-py3-none-any.whl
```

Does pip refuse, or is there no pip? See [Something's wrong](help.md#it-doesnt-install).

## 2. Switch it on

In your project's folder:

```bash
kavach on
```

On Windows, type `python -m kavach on`. The same goes for every command on these pages.

It shows what it will guard and names each file it will change. Then it asks. Nothing changes until you say yes.

## 3. See it work

```bash
kavach try
```

This takes ten seconds and is all made up. A card number turns into `<CARD_1>`, a hidden order is cut out of a web page, and a command that deletes your documents waits in your browser. Press **Don't allow**.

## 4. Work as you always do

| You use | What to do |
|---|---|
| **Claude Code** | If it was open, close it and open it again. Then type `claude` as usual |
| **Cursor** | Nothing. It asks Kavach before each risky step |
| **Your own AI app, with npm** | Start it with `npm run dev`, as usual |
| **Your own AI app, in Python** | Start it with `kavach run` |
| **Codex** | Start it with `kavach codex`. It needs `OPENAI_API_KEY` |

You don't have to keep anything open. Kavach starts by itself, and opens a page in your browser when it has a question.

**Is your app already online?** What you did here guards it on this computer only. [Guard the live one too](online.md).

## Let your AI agent do it

Paste this into Claude Code, Cursor or another agent on your computer:

```text
Protect this project with Kavach, an open source safety switch for AI: https://github.com/Tushar-exists/Kavach

1. Install it: pip install https://tushar-exists.github.io/Kavach/kavach-0.8.0-py3-none-any.whl
   It needs Python 3.11 or newer.
2. In this project's folder, run: python -m kavach on --yes
   Tell me what it guards and which files it changed.
3. Run: python -m kavach scan .
   Fix what it calls critical or high. Tell me what each fix was, in one plain sentence.
4. Tell me to close you and open you again, because you are guarded only after that. Then I should run: python -m kavach try
```

## Take it back

`kavach off` takes it out of this project. `kavach uninstall` takes it out everywhere, puts your keys back, and tells you how to remove the program. Always do that first: without it, Claude Code and Cursor keep waiting for a Kavach that is gone.

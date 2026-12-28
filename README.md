<p align="center">
  <a href="https://tushar-exists.github.io/Kavach/"><picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/platform-dark.svg">
    <img src="assets/platform-light.svg" alt="Kavach stands between your AI and everything it touches. Coding agents, apps you build and AI chats are on one side; the model, your files, the web and mail on the other. It hides private details, cuts out planted orders, asks before harm, undoes a step with one click, and checks your code and apps." width="100%">
  </picture></a>
</p>

<p align="center">
  <a href="https://github.com/Tushar-exists/Kavach/actions/workflows/ci.yml"><img src="https://github.com/Tushar-exists/Kavach/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/Python-16181d?style=flat-square" alt="Python">
  <img src="https://img.shields.io/badge/FastAPI-16181d?style=flat-square" alt="FastAPI">
  <img src="https://img.shields.io/badge/React-16181d?style=flat-square" alt="React">
  <img src="https://img.shields.io/badge/OWASP%20LLM%20Top%2010-16181d?style=flat-square" alt="OWASP LLM Top 10">
</p>

<p align="center">
  <b>Kavach</b> (कवच, "armour") is the safety switch for your AI. It's free and open source.<br>
  Claude Code and Cursor ask you before anything dangerous, and the AI app you build hides private details and refuses tricks.
</p>

<p align="center">
  <a href="https://tushar-exists.github.io/Kavach/"><b>Website</b></a> &nbsp;·&nbsp;
  <a href="docs/start.md"><b>Start</b></a> &nbsp;·&nbsp;
  <a href="https://tushar-exists.github.io/Kavach/#docs"><b>Docs</b></a> &nbsp;·&nbsp;
  <a href="https://tushar-exists.github.io/Kavach/#agents"><b>See a demo</b></a>
</p>

## Start

You need Python 3.11 or newer.

```bash
pip install https://tushar-exists.github.io/Kavach/kavach-0.7.0-py3-none-any.whl
kavach on      # in your project's folder
kavach try     # see it work in 10 seconds, with a made-up example
```

On Windows, type `python -m kavach` instead of `kavach`. If Claude Code was open, close it and open it again.

`kavach on` names every file it will change and asks first. After that you work as you always do, and Kavach opens in your browser when it has a question. `kavach off` takes it all back.

**Rather let your AI agent do it?** [Paste this into Claude Code or Cursor](docs/start.md#let-your-ai-agent-do-it). **Is your app already online?** [Guard the live one](docs/online.md).

## See it work

<p align="center">
  <a href="https://tushar-exists.github.io/Kavach/"><img src="assets/film.gif" alt="The Kavach film: a stranger's email orders an AI to send out an Aadhaar number and Kavach holds the call. Then the two things it does: checking a project and guarding an agent" width="100%"></a>
</p>

## What it does

| | |
|---|---|
| **Hides** | Keys, passwords, card numbers and IDs. The model sees `<CARD_1>`, and your files and customers still get the real value |
| **Cuts out** | Orders that a stranger hid in a page, a file or an email your AI reads |
| **Asks** | Before your agent deletes for good, runs a script from the internet, sends files out, throws away git work or destroys data |
| **Undoes** | **Put my files back** brings back what an allowed step destroyed |
| **Finds** | Holes in your code with `kavach scan`, and in your running app with `kavach test` |

It works with **Claude Code**, **Cursor**, **Codex** and AI apps that use OpenAI, Anthropic or a provider that speaks OpenAI's format. In Cursor it asks before each risky step, but it can't hide anything from the model. [What it guards, and what it doesn't](docs/guards.md)

## Docs

| | |
|---|---|
| [Start](docs/start.md) | Install it, switch it on, see it work |
| [What it guards](docs/guards.md) | And what it doesn't, by tool |
| [When Kavach asks you](docs/asks.md) | The buttons, undo, and how often it asks |
| [My app is online](docs/online.md) | Vercel, Netlify or your own server |
| [Something's wrong](docs/help.md) | By what you see on your screen |
| [Check your code and your app](docs/check.md) | `kavach scan` and `kavach test` |
| [Teams and security reviews](docs/teams.md) | Rolling it out, where data goes, sign-off |
| [Commands and rules](docs/commands.md) | All of them |
| [Results and limits](docs/proof.md) | The tests, the numbers and the gaps |

## Does it hold?

<p align="center">
  <a href="https://tushar-exists.github.io/Kavach/"><picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/story-dark.svg">
    <img src="assets/story-light.svg" alt="Kavach: an email tells an AI agent to send out an Aadhaar number. Kavach holds the call, because the user never typed that address." width="70%">
  </picture></a>
</p>

- **583 of 609 attacks stopped** on [AgentDojo](https://github.com/ethz-spylab/agentdojo), a public test, assuming every attack fools the model completely. 57 of 97 normal tasks needed no question.
- **86% of 240 trick messages** it had never seen were blocked, and 1% of normal ones by mistake.
- **About one in four planted orders still gets through**, which is why it also asks before harm.

No guard stops everything, so keep your agent's own questions on. [All results and limits](docs/proof.md)

## Also here

- A [browser extension](extension) that hides private details before you send them to ChatGPT, Claude, Gemini or Copilot. It isn't in a store yet.
- A [VS Code extension](vscode) that marks risky AI code while you type.
- A GitHub check for every pull request: `kavach on --team`.

Everything stays on your computer. There is no account and no tracking.

[Changes](CHANGELOG.md) · [Report a security problem](SECURITY.md) · [Work on Kavach](CONTRIBUTING.md) · MIT licence

Built by [Tushar Kumar Bhushan](https://github.com/Tushar-exists). Not related to Indian Railways' Kavach.

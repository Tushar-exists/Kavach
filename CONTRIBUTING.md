# Work on Kavach

A bug report helps as much as code. Please use made-up keys and data in it. For a way around Kavach, see [SECURITY.md](SECURITY.md) instead.

## Set it up

```bash
pip install -e '.[dev]'
(cd web && npm ci && npm run build)      # the app, which kavach then serves
pytest -q && ruff check .
docker build -t kavach . && docker run -p 8787:8787 kavach
```

## How it fits together

```
kavach/
  policy.py      reads the policy and works out which checks and clauses apply
  scan/          reads a project: Python by syntax tree, the rest line by line
  server.py      the gateway for a team or a product
  switch.py      kavach on and off: guards a project from now on
  cursor.py      what Cursor runs before each step, and steps.py, which judges it
  launch.py      kavach claude and kavach run: starts everything
  app.py         the window: what waits, your answers, your rules
  commands.py    what a shell command would do
  gateway.py     the routes for Claude Code, Codex and apps started with kavach run
  apps.py        what an app you built may send and do
  drift.py       notices when a provider answers with another model
  agents.py      what a coding agent may see and do
  mcp.py         the MCP tools
  keys.py        Kavach keys, stored as hashes
  guard.py       decides: allow, mask, flag or block
  detect.py      word rules in three languages, defined in lexicon.yaml
  classifier.py  character n-grams + logistic regression, for what the rules miss
  tools.py       which tools an agent may call, and with whose data
  pii.py         finds, masks and restores personal data
  spoken.py      codes that people say or type, with the words for them in spoken.yaml
  audit.py       tamper-evident log
  redteam.py     scoring, and the gate CI runs on every push
web/             the app and the website: React, TypeScript, Tailwind
vscode/          the editor extension
action.yml       the GitHub Action
```

The scanner never runs the code it reads. In the gateway, rules run first because they can name the exact words that fired. The model then catches rephrasings. It is trained from [`training.yaml`](kavach/training.yaml), and its numbers are in a plain file that a test checks against that training. The trade-offs, and what broke along the way, are in [docs/DESIGN.md](docs/DESIGN.md).

## Before you send a change

- Say what someone using Kavach will notice.
- A change in what Kavach catches needs a test, and a look at what it now catches by mistake.
- Words that people read are plain and short. No "gateway" or "registry" where a beginner sees it.

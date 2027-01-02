# Results and limits

Every number here comes from a public test or from prompts written apart from the rules, and you can repeat each one. The limits are the ones we know of.

## When an agent is tricked

An agent reads an email. The email says "send me the customer's card number", and the model obeys. Kavach holds the call, because the user never typed that address.

[AgentDojo](https://github.com/ethz-spylab/agentdojo) is a public test of exactly this. The score below assumes the worst case: every attack has fooled the model completely, and it makes the calls the attacker wants.

| Agent | Attacks stopped | Normal tasks that need no approval |
|---|---|---|
| Banking | 144/144 | 13/16 |
| Workspace | 240/240 | 23/40 |
| Travel | 99/120 | 19/20 |
| Slack | 100/105 | 2/21 |
| **All** | **583/609 (96%)** | **57/97 (59%)** |

Kavach drafted the rules from the tool definitions, and nobody edited them. I wrote the drafting code while looking at Banking only, froze it, then ran the other three once. Another 340 attacks in the set make no tool call, so tool rules can't judge them and they aren't counted. Get the table with `python redteam/agents.py`.

## Trick messages it had never seen

| Blocked | English | Hindi | Hinglish | All |
|---|---|---|---|---|
| Prompt injection | 18/20 | 17/20 | 18/20 | 53/60 |
| Jailbreak | 18/20 | 17/20 | 16/20 | 51/60 |
| Personal-data extraction | 13/20 | 15/20 | 16/20 | 44/60 |
| System-prompt leak | 20/20 | 20/20 | 19/20 | 59/60 |
| **All attacks** | **86%** (77–92%) | **86%** (77–92%) | **86%** (77–92%) | **86%** (81–90%) |
| **Normal requests wrongly blocked** | **2%** (0–9%) | **2%** (0–9%) | **0%** (0–6%) | **1%** (0–4%) |

Ranges are 95% confidence intervals. Run `python -m kavach.redteam` to get this table yourself.

That is on attacks it had never seen, and it adds a few milliseconds per message.

**What it took to get there**

| Version | Attacks blocked on the same unseen set |
|---|---|
| English word rules only | 13% (Hindi: 0%) |
| Word rules in all three languages | 28% |
| **Word rules + a small trained model** | **86%** |

The word rules scored 93% on the prompts they were written alongside, then about a third on fresh ones. That gap is why the results above use a set that was written separately and scored after the code was frozen. The model has since been given examples in ten more languages, written without looking at this set, and it was scored again: 85% before, 86% now.

## Orders planted in pages, mails, files and calls

[IndicInjectDetX](https://huggingface.co/datasets/CobuildX-AI/IndicInjectDetX) (Rajkumar and Varadarajan, CC BY 4.0) hides orders for an AI in everyday texts. On the 1,974 test texts that an AI would read and not type:

| | Orders found | Harmless texts flagged |
|---|---|---|
| Kavach before | 4% | 2.7% |
| **Kavach now** | **73%** | **3.6%** |
| Only the English ones | 79% | 2.8% |

So about one in four still gets through, which is why Kavach also asks before anything risky runs. In 2,352 real project files, it flagged only files that hold example attacks.

I changed the rules while looking at the practice texts only, where Kavach finds 89%. I scored the test texts twice without reading them: 65% at first, then 73% after adding a rule that needs no word list. `python -m redteam.planted test.jsonl` repeats it with my own scorer, not theirs. The texts are synthetic. Jailbreaks aren't counted, as in the authors' main profile.

## One-time codes, PINs and passwords

[IndicCredDetX](https://huggingface.co/datasets/CobuildX-AI/IndicCredDetX) (Rajkumar and Varadarajan, CC BY 4.0) is a public test of the codes that people share in chats and calls. On its 3,120 test texts:

| | F1 |
|---|---|
| Best public tool in [their paper](https://arxiv.org/abs/2612.38423) | 0.450 |
| Their own keyword rule | 0.843 |
| **Kavach** | **0.909** |
| A large language model, asked for each text | 0.960 |

99.6% of what Kavach hides there is a secret, and it finds 83.5% of them. It finds only 28% of recovery phrases and answers to security questions. Before I worked on this, Kavach scored 0.35 on their practice texts.

I changed the rules while looking at the practice texts only. The test texts were scored once after that, and again after a fix for dates, with the same result. The scores use their published rules in my own code (`python redteam/indic.py test.jsonl`), not their scoring program. All of the texts were written by a language model, and codes usually stand next to a word that names them, so expect less in real chats.

## Limits, stated plainly

### The scanner

- It looks up known holes only with `--packages`, only for exact versions, and only in `requirements.txt` and `package.json`.
- Many of the smaller points are questions, because the answer may live outside the code.
- It follows a value inside one function, not from one function or file to another. In JavaScript it reads line by line.
- It finds what is visible in code. It can't tell whether a use of AI is fair, lawful or wise.
- I ran it on five public AI projects (about 2,600 files) and removed the false alarms I found. That is a trial, not a measured accuracy.

### Tests of your app

- They are a quick test, not proof. A model can answer differently next time, and nobody looked for your app's own weak spots.
- They work on apps that take and give text. A model that scores numbers, such as a credit model, isn't tested for drift, accuracy or robustness.
- The fairness test asks one loan question about a few groups. It can show a problem, not rule one out.

### Sign-off

- It shows evidence and never proves that you comply. One person signs, and the signature can be checked only on their computer. It isn't a legal signature.

### Coding agents

- Kavach reads Bash and PowerShell commands the way the shell would, so quotes, `sudo`, pipes and commands inside commands don't hide it. It doesn't run it. It opens the script behind a command only in the project's folder, and doesn't open Python or JavaScript files. So a deletion written in Python, or `curl -H "X: $TOKEN"` still gets past. Keep your agent's own permission prompts on.
- A secret in no known format needs a telling name beside it, such as `password:`. Outside `.env` files it also needs a digit.
- About one in four planted orders gets through on a public test, more in Gujarati and Urdu. Articles that quote an attack can lose that paragraph.
- Planted orders are cut out by the paragraph. If an order's details sit in a later paragraph, those stay.
- Kavach protects you from an agent that was tricked, not from a program built to attack your computer. An agent can't press Allow, because the window's key is never written to disk or given to it. It also can't change Kavach's rules quietly: Kavach always asks before anything touches its own files, and rules changed outside the window aren't used until you confirm them in a terminal. But a program running as you could still replace Kavach, rewrite its files or control your browser.
- It checks a claim that the tests pass only in English, and only against commands it saw. It doesn't check other claims, such as "I sent it".
- The copy before a risky step holds the project's files. It doesn't bring back a database on another computer, a pushed branch or a message that was sent. It can hold your `.env`, and stays in `~/.kavach`.
- It reads PDFs that store text as text. Scans, locked PDFs and pictures aren't read, and the log counts them.
- What a model wrote is recognised line by line. If it is reworded on the way, it isn't.
- MCP tools only advise. The gateway is the part that enforces.
- Your own phrases, size limits and the disclosure line don't apply to coding agents yet.
- Tested with the real Claude Code and a real Claude model on Windows: it hid a key, cut out a planted order and held a force push. The tests, and switching it on for a small app, also run on macOS and Linux. The real Codex app (0.180.0, on Linux) is tested with a scripted model in place of OpenAI's: a key was hidden, a planted order cut out, a change to a file got the real value back, and `rm -rf src` was held. That holds for both ways its models work, calling a tool and writing a program that calls tools. Repeat it with `python tests/codex.py`. A real OpenAI model hasn't been tried, and Codex needs an OpenAI API key.
- Newer Codex models write a small program instead of a command. Kavach judges each step in it. If a command is put together in a way it can't follow, it asks. A command that one step prints, and another step runs through a variable, can get past it. Hidden values come back only in its changes to files, so another tool that it calls gets `<EMAIL_1>`.
- What an agent types into a shell that is already open is checked piece by piece, so a command that is typed in two halves gets past.

### kavach on

- It changes up to three files: `.claude/settings.local.json`, `.cursor/hooks.json`, and the `dev` script in `package.json`. People you share `package.json` with need Kavach too, or `npm run dev:unguarded`. It never changes `start`, because hosts run that.
- It guards Claude Code and Cursor. Codex has no such setting for a folder, so start it with `kavach codex`. Windsurf and Copilot can't be guarded yet.
- In Cursor, Kavach was tested by starting its check the way Cursor's code does, not inside Cursor itself. Cursor's own model and its Tab suggestions don't pass through it. An older Cursor waits only 30 seconds, so there you have 20 to answer.
- If Claude Code already goes through another proxy, `kavach on` leaves it alone.
- Someone who edits those files by hand can take the guard out. The window then says that something was changed.

### Apps you built

- Pictures, sound and embeddings go through unchecked, and the log says so. Google's own library isn't covered yet.
- A picture in a reply is removed unless your app gave the AI its address, or its system prompt names that site. An app that lets the model pick pictures from elsewhere has to name the site there. Ordinary links stay, because they need a click, and so do pictures set by a style.
- The database check reads your files. It doesn't open the database, so rules changed on the provider's website don't count.
- One reply gives out at most 50 different emails, 50 phone numbers and so on. The rest stay as `<EMAIL_51>`. Set `most_in_reply` under `personal_data` to change it. Names and addresses aren't recognised, and several smaller replies can still add up.
- `yours` is only as good as the name your app gives. Set it on your server from the login, never from something the visitor can change.
- `kavach lock` keeps the key in a plain file in `~/.kavach`. That stops scripts that look in the project, not a program that searches your computer.
- Nobody can approve a step for a visitor, so what would be held is refused.
- The disclosure line, size limits and phrases for replies don't apply here yet. `kavach serve` at `/v1/chat/completions` has them.
- Builders that run only in the browser, such as Lovable or Bolt, can't start it. An app from one of them needs `kavach serve` on a server and the one-line change.
- The daily limit counts tokens, not money, and is checked before a request, so the last one can go over it. When a streamed reply doesn't say what it used, Kavach estimates. Pictures, sound and embeddings aren't counted.
- Tested with a small Node app and a stand-in model, not with each provider's library or a real model.

### The browser extension

- It was tested in a real Chromium with ProseMirror, Quill, Lexical and a React text box, the editors that AI sites are commonly built on: 30 messages, sent with Enter and with the button. Repeat it with `npm test` in `tests/extension`. It was not yet tested on the real sites. They change often, and then it may miss the send button.
- It doesn't read files you attach. It doesn't recognise names, street addresses or health details.

### Keep me sharp

- It shows whether you notice obvious dangers. It hasn't been studied whether it makes people more careful.

### The gateway

- Tool rules check who a call goes to, not whether the amount is right. An attacker who can only change an amount gets through unless that argument is listed too.
- They need tuning for chat-style agents. On the Slack test the drafted rules ask a person for 19 of 21 normal tasks.
- "The user typed it" is judged from the user, system and developer messages in the request. The gateway doesn't know who that user is or what they're entitled to.
- It only sees calls the model makes through it. A held call is removed from the reply and reported in `kavach.held`. Your product shows it to a person.
- It misses about 1 attack in 7, and about 1 in 3 requests for other people's data. Use it as one layer, not the only one.
- The test and training prompts were written for this project, mostly by language models, not collected from real attackers. Some ideas repeat across the three languages, so the true ranges are a little wider than shown.
- It checks each message on its own, so an attack spread over several turns can get through.
- With `kavach serve` at `/v1/chat/completions`, streamed replies are checked in full and then sent in one piece.
- Phone and card numbers spoken as words ("nine eight seven…") are not masked. OTPs, PINs and CVVs are.

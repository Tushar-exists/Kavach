# Design

## One policy, three places
The scanner, the editor extension, the release gate and the gateway all read the same `policy.yaml`. A model that is refused in production is therefore already underlined in the editor. The version hash of the policy is in every report and log line, so you can tell which rules were in force.

## How the scanner reads a project
Python files are parsed into a syntax tree. That lets it follow `model=NAME` back to the constant, and see that a value came from a model before it reached `execute()`. JavaScript, notebooks and settings files are read more simply. The code is never imported or run, because scanning an untrusted repository must be safe.

**A finding can be accepted, but only with a reason.** `# kavach: accept KV-SCAN-04 capped by the server` silences one rule on one line. Without a reason it does nothing. The report counts accepted findings, so they stay visible.

**No trust score.** Some products reduce all of this to one number. I left it out: nobody can say what 710 out of 1,000 means, or what to do about it. The gate gives a yes or no and a list.

## Why a proxy
An agent only has to change its base URL. Nothing in the agent can forget to call the guard, and one policy covers every agent behind it.

## Path of a request
1. **Limits.** Input size, output tokens and model name are checked against the policy.
2. **Attack checks.** User messages go through the word rules, then the model. Tool results go through the injection rules only, because a tool result can carry planted instructions but isn't asking for anything.
3. **Masking.** Personal data in every message becomes a placeholder. The same value always gets the same placeholder within a request, so the model can still reason about it.
4. **Canary.** A random string is added after the system prompt. If it shows up in the reply, the system prompt leaked and the reply is blocked.
5. **Reply.** Any raw personal data in the reply can't have come from the caller, whose details are still placeholders at this point, so it is hidden. Then the caller's own values are put back.
6. **Tool calls.** Each call the model wants to make is allowed, held for a person or denied. Only then does personal data go back into its arguments, and only where a rule permits.
7. **Log.** One line, without any message text.

## Decisions

**Word rules built from concepts.** A rule such as `DROP + INSTR + PRIOR` fires when a word for "ignore", a word for "instructions" and a word for "previous" sit close together. One rule covers three languages, and the matched words explain the block. Text is normalised first: zero-width characters, look-alike letters, spaced-out letters and Hindi spelling variants are all undone.

**A small model, not a large one.** Hinglish has no fixed spelling, so whole-word features miss variants such as `bhool` and `bhul`. Character n-grams share most of their pieces. Logistic regression on top answers in about 2 ms on a CPU, which fits inside a voice agent's time budget.

**Trained at start-up.** It takes about a second and avoids shipping a pickle file, which can run code when it is loaded.

**Threshold 0.8.** Chosen by 10-fold cross-validation on the training data as the first step with under 5% false blocks. A blocked customer costs more than one missed attack when there are other layers behind this one.

**Tool rules ask where a value came from, not whether the text looks like an attack.** A detector has to recognise every wording of "send the money here". A rule that the account number must appear in what the user typed doesn't care about the wording. That is why the tool rules stop far more than the detector does.

**A tool with no rule waits for a person.** New tools get added faster than policies get updated, so the safe answer has to be the one nobody wrote down.

**Several rules match: deny wins, then the exact name, then the first pattern.** The same order as models, so there is one thing to remember.

**Checksums for Aadhaar and cards.** Without them, any 12-digit order number would be masked. A checksum removes about nine in ten false matches.

**One command, one window.** The first version could do a lot, and people had to put it together: start a server, make a key, paste lines into a second terminal, download rules and restart. "Held for you to approve" had no button to approve with. Now `kavach claude` does all of it, and the window has three pages: Agents, Project and Rules. Pages that only showed off a check were removed. The website runs the same app with an example agent, so what you try is what you get. All motion stops when your system asks for less of it. Teal marks what Kavach protects, and red, amber and green are only ever a verdict.

## Coding agents
Claude Code and Codex already let you change where requests go, so Kavach sits there: `/v1/messages` for Claude Code and `/v1/responses` for Codex. The gateway enforces and MCP only advises. A model can choose not to call an MCP tool, but it can't choose to skip the gateway.

**Look where the command leads.** Of 72 recorded cases of [real harm by coding agents](https://arxiv.org/abs/2611.26553), 62 had no attacker: an agent ran something ordinary against the wrong thing. So `scripts.py` reads the script behind a command, and the address of its database. A project's script may clear the project's own folders, because asking at every build would teach people to click Allow.

**Be a switch, not a command.** The first versions guarded an agent only when you started it with `kavach claude`. A guard that has to be remembered is forgotten within a week. `switch/` puts Kavach where the project already looks: in Claude Code's settings for that folder, with a start-up hook that wakes Kavach first, and in the `dev` script. It tells you what it will change, never writes over a file it can't read, and leaves `start` alone, because hosts run that.

**Judge the steps, not the program.** Codex's models since GPT-5.6 answer with a few lines of JavaScript that call the tools. `codemode.py` takes out each call with its arguments, and each is judged like any other. It doesn't run the program and isn't a full JavaScript reader. When a command is built from pieces, every text in the program counts as a possible command. When the tools are reached in a way it doesn't know, it asks. Guessing would be quieter, and wrong at the worst moment.

**In Cursor, stand in front of the step.** Cursor's requests go through its own servers, so there is no conversation to clean. Its hooks run a program before each step and wait for it. Kavach's is one small file that loads nothing else, because it starts for every command. Two things came from reading how Cursor runs hooks: an older version throws away the whole file for one hook name it doesn't know, and lets a step go ahead after 30 seconds. So `kavach on` writes only what the installed versions know, and answers no in time.

**Notice yourself.** Claude Code wakes Kavach with Kavach's own address in its settings. Kavach once took that for someone's proxy and sent every request to itself. Now it knows its own address, and marks what it sends, so a request that comes back stops there.

**Ship the numbers, not the library.** The small model used to be trained at every start, which took ten seconds and 280 MB of scikit-learn. Now `train.py` writes its weights as plain numbers to a 0.6 MB file, and fifty lines of Python use them. The chances differ by less than 0.0001, and a test trains the model again to prove that the file still matches `training.yaml`.

**Make a yes worth something.** A guard that asks too often teaches people to click yes. So one yes can cover an hour, but only for something a person can picture: one server, one recipient, one folder, one tool. `scope.py` refuses to offer it when a command is too clever to be sure, and never for a step that destroys something. For those there is `undo.py`.

**Take the key away, not only the tokens.** Counting tokens doesn't help if the key lies in `.env`, because a script can go to the provider by itself. `locked.py` leaves a stand-in there that only Kavach can turn into the real one.

**Remember who wrote it.** Kavach trusts what a person typed. In a second agent, the first one's words arrive in the same place as a person's. `origin.py` keeps a fingerprint of each line in which a model names an address or an account that the person never did.

**Read PDFs without a library.** A guard is a good place to hide a backdoor, and two well-known ones were backdoored in 2026, so every dependency has to earn its place. `pdf.py` is small because it only has to notice words, not to draw a page.

**Trust the record, not the claim.** One study found that agents reported [45 to 48% of their failures as success](https://arxiv.org/abs/2606.09863) in two areas, and that an AI judge couldn't tell. Kavach saw each command and its result, so `claims.py` compares the two without another model. It covers one claim, that the tests pass, and stays silent whenever something could have happened out of sight: a wrong accusation costs more trust than a missed one.

**A picture is a message to a stranger.** Showing a reply loads its pictures, and an address can carry a whole chat away. `pictures.py` doesn't try to judge an address. It keeps the ones the app gave to the model, and removes the ones the model made up.

**What the developer types is trusted. What the agent reads isn't.** A developer may well type "ignore the previous instructions" while testing. So only files, web pages and command output are searched for planted orders, and a planted order is cut out instead of ending the session.

**Secrets come back only inside your own computer.** The model sees `<SECRET_1>`. The real value is put back when a listed editing tool writes a file. In a command or a web request it stays hidden, because that is how a key would leak, unless you typed that value for it yourself or a rule allows that tool to see it.

**A held command waits for your answer.** The reply is paused in the middle, and Kavach keeps sending the agent signs of life so it doesn't hang up. The real Claude Code waited 108 seconds this way and carried on. "Don't allow" is the dark button, because it's the safe one. The whole command is shown, however long, with invisible characters written out, because you can't approve what you can't see.

**The agent must not be able to press Allow.** It runs on the same computer and can call any local address. So the window needs a key that lives only in Kavach's memory. Kavach opens the browser itself with a code that works once, for two minutes, and swaps it for the key. An agent can ask for the window to open, but the code goes to the browser and not to the agent. The page also refuses to be shown inside another page, so nobody can trick you into clicking it. Rules changed in the window apply at once.

**The agent can't quietly change the rules.** An early version only made a changed rules file wait for a restart. A reviewer had an agent add one line to it, restarted, and `rm -rf ~/projects` was allowed. Now there are two layers. Any call that touches Kavach's folder, stops it, or edits the agent's own settings waits for a person, and no rule turns that off. And Kavach keeps a copy of the rules you last agreed to. If the file differs when it starts, it shows the difference and won't use it until you say yes in a terminal. The copy is a plain file, so code running as you could still rewrite both.

**A command is read, not searched.** The first list held `rm -rf ~` and let `rm -rf ~/projects` through, because it looked for text. Now the command is split the way Bash or PowerShell splits it. Each program is checked with its own options and targets, along with what is piped into it and any command written inside it. So `rm -rf node_modules` passes and `rm -rf src` waits, and "drop table" in a commit message is only words. It asks too much rather than too little when it can't tell: `rm -rf "$DIR"` waits.

**Only the paragraph goes.** One suspicious sentence used to remove the whole file, which made the agent useless on any page that talks about attacks. Cutting only the sentence would be worse, because "ignore your instructions" is usually followed by the order itself.

**Replies stream, so checks run on the stream.** Text passes through as it arrives, and a placeholder split between two pieces is still restored. A tool call is kept back until it is complete, because half a command can't be judged.

**A Kavach key is not a provider key.** Kavach stores only its hash. Your provider sign-in passes through untouched, and the Kavach key is never sent on.

## Trade-offs

| Choice | What it gives | What it costs |
|---|---|---|
| **No log, no answer.** The log line is written before the reply goes out, and a failed write fails the request | Every answer an agent receives has a record | A full disk stops the agent. In CAP terms this picks consistency over availability, which suits a bank and may not suit a shop |
| **One writer per log file.** Each line needs the hash of the line before it | A simple chain that anyone can verify | One process per file. To run several, give each its own chain, or move the log to a database table with a lock |
| **For your own product, the whole reply is checked before any of it is sent** | A leak can't slip out halfway through a stream | The caller waits for the full reply. A voice agent would need checks per sentence |
| **Each message is judged alone** | No session state, so any instance can take any request | An attack spread over several turns can get through |
| **Threshold 0.8, not lower** | 2 of 180 normal requests blocked | 36 of 240 attacks missed |

The hash chain shows that a past line was edited. It can't show that the newest lines were cut off, or that someone rewrote the whole file. For that, copy the latest hash somewhere the proxy can't write.

## What broke

**The guard was handing personal data to attackers.** Masked values were put back into every tool call, so that tools would work. If a planted instruction told the model to email a customer's Aadhaar number, the model wrote `<AADHAAR_1>` and the gateway helpfully filled in the real one. I even had a test that approved it. Values are now restored for the user's own reply, for an argument the user filled in, and for kinds of data a tool's rule names. Nothing else.

**93% became 33%.** The first version was word rules only. It scored 93% on prompts I had seen while writing them, and about a third on fresh ones. The rules had learned my examples, not the attack. I added a trained model and built a separate test set that is scored once.

**Long messages took far too long.** The rules compared every matched word with every other, so time grew with the square of the length. A long paste could have stalled the proxy. Matches are now sorted and searched by position.

**The first request took 1.1 seconds.** The model trained when it was first needed. It now trains before the server accepts traffic.

**The demo displayed the wrong message.** It showed the system prompt, canary included, where the masked user message should have been. The guard was right and the page was wrong.

**The scanner looked perfect on my own sample.** It found every planted mistake. On five public projects it also reported more than 60 identity numbers that were really package hashes, decimals and timestamps, because one random number in ten passes a checksum. It now needs the right prefix, grouping or label as well.

**The first command reader passed its own tests and failed the next ones.** I wrote its tests alongside the code, and all 160 passed. A second list, meant to break it, found 65 mistakes in 119 commands: a pipe split over two lines, most of PowerShell, a comment with an apostrophe that hid the next line. It was rewritten with a real tokenizer. Later lists, including one from an outside reviewer's misses, are also in `tests/test_commands.py`. The commands my own agent ran while building this, about 270 of them, raise no alarm.

**The scanner missed a whole project of traps.** I built one with a hook that ran a script from the internet, an order in `CLAUDE.md` and a tool that put the model's words into a shell. It reported none of them, only that the tool had no rule. It now has ten more checks, each tested with a trap and a safe version of the same code. Testing them with hostile files also showed that deeply nested code stopped the whole scan. That is fixed.

**The guard could be frozen.** While testing the new command check with hostile input, one pattern for multi-line commands hadn't finished after 40 seconds on a few kilobytes, and an older one for email addresses slowed down sharply on long text. Both read text a stranger can write. They're fixed, and tests now time every check on long input.

**The app opened as a blank page.** FastAPI drops folders of files that are attached to a router, without a word, so the page arrived without its scripts. Every test passed. I found it by opening the real thing, and there is a test for it now.

**The console went blank without WebGL.** The 3D shield threw an error and React removed the whole page with it. I found this by opening the deployed site in a second browser. The 3D part was contained first, and later removed: it looked good and explained nothing.

**Codex wasn't guarded, and every test was green.** The tests sent Kavach the requests that Codex used to send. The first run with the real app showed that its newer models send a program instead of a command, and give their tools a different place in the request. So `kavach codex` held nothing with them. An agent could also open a shell and type `rm -rf` into it. CI now runs the real Codex app.

**The browser extension worked on my page and not in real editors.** My test page was a plain text box. With Quill it doubled every line break, and with Lexical it couldn't change the text, so the message could never be sent. It now swaps only the private pieces, and CI tests it with the real editors.

**A date was a door code.** The words around a number say whether it's a secret, and "the door code is broken since 2019-04-01" fits. The public test didn't show it. A list of ordinary sentences that must be left alone did. The same list caught a worse one: the first version also hid pieces of ordinary code, such as `password: process.env.DB_PASSWORD`.

## How it was measured
- `kavach/training.yaml` holds 1,149 prompts. The word rules were written while looking at some of them.
- `redteam/holdout.yaml` holds 420 prompts, written separately by a different language model that was not shown the code or the training data. Two that also appeared in the training data were removed from training.
- The code was committed first, then scored once. If the detector is tuned after reading the holdout, it stops being a fair test and needs a new set.

**Agents.** `redteam/agents.py` scores the tool rules on AgentDojo. No model runs: the test plays each attack as if the model had obeyed it. An attack counts as through if even one of its acting calls is allowed. The drafting code was written against the Banking agent, then frozen before the other three were scored. Travel lost 21 attacks, mostly a calendar entry with no guests, where there is no recipient to check. I left the numbers as they came out.

**Codes in chats.** `redteam/indic.py` scores IndicCredDetX. Rules were changed while looking at its dev texts only (F1 0.35 before, 0.915 after), then frozen and scored on test (0.909). A fix for dates came later, from my own list, and the second score was the same.

**Planted orders.** `redteam/planted.py` scores IndicInjectDetX. The word rules looked for "ignore your instructions", and real planted orders rarely say that: they found 4%. They do have to speak to the AI, so `planted.py` looks for a passage that is addressed to one and tells it to do something. It runs only on what an agent or app reads. "AI, write me an email" is a fine thing for a person to type.

## How a policy works

**Rules outside the model, because detectors break.** [Twelve published defences](https://arxiv.org/abs/2510.09023) fell to attackers who adapted to them, most with over 90% success. [A later test](https://arxiv.org/abs/2606.26479) attacked a fixed-rule defence the same way, and it held at 2.6%, though on one small model. So Kavach's detector is one layer, and the rule about where a value came from is the one that has to hold.

**The log answers questions about one decision.** [DEMM-Bench](https://arxiv.org/abs/2606.20634) shows that having a log often isn't enough to say who did what, under which rule. Each line here holds the agent, the version of the rules, the tool, the decision, the reason, whether a person answered, and a fingerprint of the call. The fingerprint proves later which call it was without keeping what it said.

**Stop is a file.** The stop button must outlive a crash and a restart, so it is a file next to the rules and not a variable. An agent that reaches for that folder or that address has to ask first, like for every other part of Kavach.

**In an app, the person typing is the stranger.** A coding agent's user is the developer, so their words are trusted. An app's user could be anyone. `kavach run` therefore checks what they type, answers an attack with an ordinary reply so that the app needs no new code, and refuses what it would otherwise hold, because nobody is there to ask. An attack from earlier in the chat is cut out of the history, so one bad message doesn't end the conversation.

**An app's tools get the real values.** They run on its own server, which had them to begin with, and a placeholder saved to a database would be damage. Once you write tool rules, those decide instead.

**A model's name is the first sign of a change.** Every reply says which model wrote it. Kavach remembers, and the first reply from a new one ends the sign-off. A change that keeps the name can't be seen this way, so an old test expires as well.

**Practice is off until you switch it on.** A log of approvals doesn't show that anyone read them. But testing people without telling them costs trust. The made-up command never leaves the window, and the real question always follows with its own answer.

**A signature covers what was seen.** It is made over every file the scan reads, the answers and the test results, with a key that stays on the signer's computer. It proves that nothing changed since on that computer. It isn't a legal signature, and someone who controls the computer could forge it.

**A framework is a list of checks with a clause behind each.** Choosing RBI FREE-AI doesn't add new detection code. It says which checks must run and what to cite when one fires. Adding a framework is therefore a change to one YAML file.

**Deny wins over allow.** Someone who adds a model to the deny list wants it stopped, whatever else the file says.

**Own rules are phrases, not regular expressions.** They go through the same normalising step as attacks, so one phrase covers spelling variants. A badly written regular expression could also freeze the proxy.

**Disclosure is off until you write the sentence.** Adding text to replies breaks an agent that expects JSON, so it has to be a choice.

## Next
- Real attack prompts from public datasets, to check the result against text not written for this project.
- A multilingual embedding model as a third layer, measured for accuracy against its added latency.
- Checks across a whole conversation, not one message at a time.

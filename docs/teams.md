# For teams and security reviews

What a team can do with Kavach today, what it can't yet, and what a reviewer needs to know.

## Roll it out

1. **One project first.** In its folder, run `kavach on --team`. It adds `policy.yaml` with shared rules, and a GitHub check that stops a pull request when a rule breaks. Commit both.
2. **Each developer** installs Kavach and runs `kavach on` in their own copy. That is per person and per project, because the settings are about their computer.
3. **Your live apps** go through [one shared Kavach](online.md), or `kavach serve` on your own server.

The GitHub check follows `Tushar-exists/Kavach@main`. For production, write a commit there instead, so that it changes only when you say so.

**Not there yet:** approvals from somewhere other than the developer's own screen, one switch for all computers, single sign-on, and a shared window for the log.

## One shared address

```bash
kavach serve                  # in a folder with your policy.yaml
kavach connect app            # makes a key and shows what to set
```

Each person or app gets a key of its own, and keys are stored as hashes. Roles go by the names on the keys:

```yaml
roles:
  interns: {keys: ["intern-*"], models: {allow: ["small-*"]}, daily_tokens: 500000, deny_tools: [Bash]}
```

A shared address has no window. Risky commands are stopped, and nobody is asked.

### What a shared address checks

| | |
|---|---|
| **Personal data** | Aadhaar, PAN, phone, email and card numbers become placeholders like `<PHONE_1>`. The caller gets the real value back in the reply. The model never sees it |
| **Codes in chats** | OTPs, PINs, CVVs, gate codes, passwords and login links, typed or spoken ("एक दो शून्य तीन"), in twelve Indian languages and English |
| **Attacks** | Prompt injection, jailbreaks, requests for other people's data, and attempts to read the system prompt |
| **Tool calls** | Denied tools are never offered to the model. A call with a recipient or account the user never typed is held. Personal data stays masked unless the user put it there or a rule trusts that tool with it |
| **Tool results** | Instructions planted in a tool's output |
| **Replies** | Personal data the caller never gave, and a leaked system prompt |
| **Limits** | Input size, output tokens, and which models may be called |

The rules live in [`policy.yaml`](../policy.yaml). Every log line carries the policy's hash, the rules that fired and the clause behind each one, but never the message text. Each line also holds the hash of the line before it, so `python -m kavach verify data/audit.jsonl` shows if a past entry was edited.

## For the security review

| Question | Answer |
|---|---|
| **Where does data go?** | To the model provider you already use. Kavach has no server, no account and no tracking |
| **What is stored?** | A log on that computer: which rule fired, how many values were hidden, what a person answered. Never the text of a message or a command |
| **Can the log be changed?** | Each line holds a hash of the one before. `kavach verify` shows whether a line was edited or removed from the middle |
| **What if Kavach isn't running?** | Claude Code and your app can't reach the model, and Cursor's steps don't run. It fails shut |
| **Can the agent switch it off?** | Kavach asks a person before an agent touches its files, its settings or its commands. A person with access to the computer can |
| **Where are real keys kept?** | After `kavach lock`, in a plain file in `.kavach`. That stops scripts in the project, not a program that searches the computer |
| **Who made it?** | An open source project under the MIT licence. It has had no outside security audit |
| **How do I report a hole?** | Privately, on the repository's [Security tab](https://github.com/Tushar-exists/Kavach/security) |

What it misses is in [Results and limits](proof.md).

## Evidence for a sign-off

```bash
kavach report
```

One page with the code, the running app, ten questions that only people can answer, and the clauses each is evidence for: OWASP LLM Top 10, NIST AI RMF, ISO/IEC 42001, the EU AI Act, and India's DPDP Act and RBI guidance.

Open the project in the window and go to **Sign-off** to answer and sign. The signature ends when the code, a test or an answer changes, or when the provider swaps the model.

It shows evidence. It never says that you comply, and it isn't legal advice.

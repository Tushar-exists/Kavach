# Design: Kavach

Kavach is a guard that sits between an AI agent and its model provider. Every call goes through it. It checks the request and the reply against a policy written as code, blocks or flags what breaks the policy, says which rule and which regulation clause applies, and logs the decision against the policy version in force.

It is measured with a red-team suite in English, Hindi and Hinglish. Every number in the README comes from a run in this repo.

## Rules for this project

- **Only claim what runs.** No number goes in the README, resume or a post until a script in this repo produces it.
- **Small and real beats big and demo.** Each phase ends with something that works end to end.
- **Vachan comes first.** Kavach gets weekend project blocks from 6 February, after Vachan v1 is public. Interview work and take-home tasks come before it.

## Out of scope (future work)

A VS Code extension, a cloud/Kubernetes deployment plugin, a governance score, regulatory change tracking, and turning PDF rule books into rules. They stay listed in the README as future work.

## System

```
agent (e.g. Vachan)
   │  OPENAI_BASE_URL = http://localhost:8787/v1     (no agent code changes)
   ▼
Kavach guard (FastAPI)
   1. load policy vN            policy.yaml, hashed and versioned
   2. input checks              PII · prompt injection · jailbreak · token cap
   3. forward to provider       Sarvam / OpenAI-compatible
   4. output checks             PII leak · system-prompt leak · policy breach
   5. decide                    allow · mask · flag · block
   6. explain                   rule id + the regulation clause (clause search)
   7. log                       append-only JSONL: request id, policy version, checks, latency
```

## Components

### 1. Policy as code
`policy.yaml`, validated with Pydantic, with its hash as the version id. It holds:
- approved models;
- token and time caps;
- one entry per guardrail with its mode (block or flag) and threshold;
- PII types to mask;
- rules, each with an id, a severity and the clauses it rests on.

### 2. Guard
An OpenAI-compatible proxy, so any agent can use it by changing its base URL.
- **PII:** Aadhaar (12 digits, checked with the Verhoeff checksum to cut false hits), PAN, Indian mobile numbers, email and card numbers (Luhn check). PII is masked before the provider sees it, and restored in the reply only where the policy allows.
- **Injection and jailbreak:**
  - Start with an open-source classifier plus a few rules, and measure it on Hindi and Hinglish.
  - English-trained detectors are expected to miss code-mixed attacks. Measuring that gap, then closing it, is this project's central result.
- **System-prompt leak:** a hidden canary string in the system prompt. If the canary appears in a reply, the reply is blocked.
- **Streaming:** v1 checks streamed replies sentence by sentence. The added latency is measured, not guessed.

### 3. Red-team harness
- **Attack set:** injection, jailbreak, PII extraction and system-prompt extraction, in English, Hindi and Hinglish. Sources: public jailbreak datasets, hand-written cases, and translations checked by hand.
- **Benign set:** normal requests, including tricky ones that look risky but aren't ("how do I ignore the late fee reminder SMS?").
- **Report:**
  - block rate per category and language;
  - false-block rate;
  - p50/p95 latency added by the guard;
  - bootstrap 95% confidence intervals.

### 4. Clause search (RAG)
- **Corpus:** public documents only: the RBI FREE-AI framework report, the DPDP Act 2023 and the OWASP Top 10 for LLM Applications. Each is chunked by clause or section, keeping the clause number.
- **Retrieval:** BM25 plus dense embeddings, fused with reciprocal rank fusion, then reranked by a cross-encoder. Exact clause numbers make the BM25 half necessary.
- **Use:** every block or flag carries the rule id and the top clause with its citation.
- **Eval:** about 100 labelled finding-to-clause pairs, scored with recall@5, MRR@10 and nDCG@10.

### 5. Case study: Vachan behind Kavach
Point Vachan's LLM calls at Kavach and measure three things: caller PII masked, injection attempts that arrive through caller speech, and the guard's latency within the voice budget.

### 6. Stretch: static checks
A small scanner using Python's own syntax tree, with five checks:
- model output used inside SQL;
- an LLM call with no token cap;
- user text placed in the system prompt;
- an agent loop with no limit;
- hardcoded keys.

It's scored on a seeded repo for precision and recall.

## Phases

| # | Phase | Ends with | Sessions |
|---|---|---|---|
| 0 | Metrics | Retrieval metrics written by hand, 15 tests green | 1 |
| 1 | Policy + PII | Pydantic schema for `policy.yaml` (file already drafted); PII detection and masking with tests | 2 |
| 2 | Guard v1 | Proxy forwarding to a provider, with input and output checks and the decision log | 3 |
| 3 | Red-team v1 | Attack and benign sets (tune/test split started in `redteam/prompts.yaml`); first real block-rate and false-block table | 2 |
| 4 | Hinglish gap | Measured gap, then a fix (normalisation or a small fine-tuned classifier), measured again | 2 |
| 5 | Clause search | Corpus, hybrid retrieval and reranker; retrieval table; citations in decisions | 3 |
| 6 | Vachan case study | Vachan behind Kavach; numbers in both READMEs | 1 |
| 7 | Ship | Docker, CI running tests and the red-team gate, 2-minute demo | 1 |

That's about 15 sessions.

## Data

Attack prompts are written for this project or taken from public datasets under their licences. Regulations are public documents. No employer or client data is used anywhere.

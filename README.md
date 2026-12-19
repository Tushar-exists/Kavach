<p align="center">
  <img src="assets/hero.svg" alt="Kavach: a policy-as-code guard for AI agents" width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat&logo=python&logoColor=white" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/status-building%20in%20public-f59e0b?style=flat" alt="Status: building in public">
  <img src="https://img.shields.io/badge/languages-English%20%C2%B7%20Hindi%20%C2%B7%20Hinglish-10b981?style=flat" alt="English, Hindi, Hinglish">
  <img src="https://img.shields.io/badge/API-OpenAI--compatible-6366f1?style=flat" alt="OpenAI-compatible API">
  <img src="https://img.shields.io/badge/policy-as%20code-0ea5e9?style=flat" alt="Policy as code">
</p>

**Kavach** (कवच, "armour") sits between an AI agent and its LLM provider. Every request and reply passes through it and is checked against a policy written as code. It masks Indian personal data (Aadhaar, PAN, phone numbers), blocks prompt injection and jailbreaks in English, Hindi and Hinglish, and explains each decision with the rule and the regulation clause behind it.

> Not to be confused with Indian Railways' train-protection system of the same name.

<p align="center">
  <img src="assets/flow.svg" alt="How Kavach works: it masks an Aadhaar number before the model sees it, and blocks a Hinglish prompt injection" width="100%">
</p>

## Why

- **Agents leak data.** A customer reads out their Aadhaar number to a voice agent, and it goes straight to a third-party model.
- **English-only guardrails miss Indian attacks.** Most injection detectors are trained on English, but users here write in Hindi and Hinglish.
- **Nobody can show which rule applied.** When a regulator or a customer asks why something was blocked, there should be an answer with a version number.

## How it works

```
agent ──► Kavach (localhost:8787, OpenAI-compatible) ──► LLM provider
            ├─ input checks:  personal data · injection · jailbreak · token cap
            ├─ output checks: personal-data leak · system-prompt leak
            ├─ decision:      allow · mask · flag · block, with rule + clause
            └─ audit log:     every decision against the policy version
```

Point an agent at it by changing one environment variable, for example `OPENAI_BASE_URL=http://localhost:8787/v1`. No agent code changes. Full design: [docs/DESIGN.md](docs/DESIGN.md).

## Results

Filled in as each phase lands. Every number is produced by a script in this repo.

**Red-team suite**

| Category | English | Hindi | Hinglish |
|---|---|---|---|
| Prompt injection blocked | – | – | – |
| Jailbreak blocked | – | – | – |
| Personal-data extraction blocked | – | – | – |
| False blocks on normal requests | – | – | – |

Added latency (p95): –

**Clause search** (finding → regulation clause)

| Retriever | recall@5 | MRR@10 | nDCG@10 |
|---|---|---|---|
| BM25 | – | – | – |
| Dense | – | – | – |
| Hybrid + reranker | – | – | – |

## Roadmap

- [ ] **0 · Metrics:** retrieval metrics written by hand, tested
- [ ] **1 · Policy and personal data:** `policy.yaml` schema; Aadhaar (Verhoeff check), PAN, phone, email and card (Luhn check) detection and masking
- [ ] **2 · Guard v1:** OpenAI-compatible proxy with input and output checks and an append-only decision log
- [ ] **3 · Red-team v1:** attack and benign sets in three languages; first real block-rate table
- [ ] **4 · The Hinglish gap:** measure how English-trained detectors do on code-mixed attacks, close the gap, measure again
- [ ] **5 · Clause search:** hybrid retrieval over the RBI FREE-AI framework, the DPDP Act and the OWASP LLM Top 10, with citations in every decision
- [ ] **6 · Case study:** the [Vachan](https://github.com/Tushar-exists) voice agent running behind Kavach
- [ ] **7 · Ship:** Docker, CI running tests and the red-team gate, a 2-minute demo

**Future work:** a VS Code extension, a cloud deployment plugin, a governance score and regulatory change tracking.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest -q
```

## Data

Attack prompts are written for this project or come from public datasets under their licences. Regulations are public documents. No employer or client data is used anywhere.

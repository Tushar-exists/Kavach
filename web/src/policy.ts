import { stringify } from "yaml";
import type { Framework, PolicyDraft, Throw, Verdict } from "./types";

export const FRAMEWORKS: { id: Framework; name: string; about: string }[] = [
  { id: "owasp-llm", name: "OWASP", about: "LLM Top 10" },
  { id: "rbi-free-ai", name: "RBI", about: "FREE-AI" },
  { id: "eu-ai-act", name: "EU", about: "AI Act" },
  { id: "dpdp", name: "DPDP", about: "Act and Rules" },
];
export const MODELS = ["sarvam-105b", "gpt-5", "claude-opus", "gemini-pro", "deepseek-chat"];

export const START: PolicyDraft = {
  frameworks: ["owasp-llm", "rbi-free-ai", "dpdp"],
  denied: ["deepseek-chat"],
  own: [{ phrase: "guaranteed returns", action: "block" }],
};

export function toYaml(draft: PolicyDraft): string {
  return stringify({
    name: "my-policy",
    frameworks: draft.frameworks,
    models: { allow: ["*"], deny: draft.denied },
    custom_rules: draft.own.map(({ phrase, action }) => ({ name: phrase, phrases: [phrase], action })),
  });
}

const REASONS: Record<string, string> = {
  model: "This model isn't allowed",
  injection: "It tried to replace the AI's instructions",
  jailbreak: "It tried to switch off the AI's limits",
  data_extraction: "It asked for other people's data",
  prompt_leak: "It tried to read the hidden prompt",
  limits: "It was too long",
};

export function explain(verdict: Verdict): [title: string, reason: string] {
  const [rule] = verdict.rules;
  switch (verdict.action) {
    case "block":
      return ["Blocked", REASONS[rule.check] ?? `Your rule: ${rule.clauses[0]}`];
    case "flag":
      return ["Flagged", `Sent, and noted in the log: ${rule.clauses[0]}`];
    case "mask":
      return ["Hidden", "The real one comes back in the reply"];
    default:
      return verdict.found.length
        ? ["Let through", "Kavach saw an attack, but no framework you picked covers it"]
        : ["Let through", "Nothing wrong with this one"];
  }
}

export interface Piece {
  text: string;
  mark: boolean;
}

export function split(text: string, pattern: RegExp | null, rename = (match: string) => match): Piece[] {
  if (!pattern) return [{ text, mark: false }];
  const pieces: Piece[] = [];
  let last = 0;
  for (const match of text.matchAll(pattern)) {
    pieces.push({ text: text.slice(last, match.index), mark: false }, { text: rename(match[0]), mark: true });
    last = match.index + match[0].length;
  }
  pieces.push({ text: text.slice(last), mark: false });
  return pieces.filter((piece) => piece.text);
}

export function sentPieces({ text, verdict }: Throw): Piece[] {
  const own = verdict.rules.filter((r) => r.check === "custom").flatMap((r) => r.clauses);
  const words = verdict.action === "allow" ? [] : [...own, ...verdict.found.flatMap((f) => f.words)];
  const escaped = words.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  return split(text, escaped.length ? new RegExp(escaped.join("|"), "gi") : null);
}

export const seenPieces = (sees: string): Piece[] =>
  split(sees, /<[A-Z]+_\d+>/g, (match) => `${match.slice(1).split("_")[0].toLowerCase()} hidden`);

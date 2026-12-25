import { stringify } from "yaml";
import catalogue from "./frameworks.json";
import type { Decision, Framework, Kind, PolicyDraft, Verdict } from "./types";

export const FRAMEWORKS = catalogue as Record<
  Framework,
  { name: string; edition: string; status: string; source: string; clauses: Record<string, string> }
>;
export const MODELS = [
  { id: "sarvam-105b", vendor: "Sarvam AI" },
  { id: "gpt-5", vendor: "OpenAI" },
  { id: "claude-opus", vendor: "Anthropic" },
  { id: "gemini-pro", vendor: "Google" },
  { id: "deepseek-chat", vendor: "DeepSeek" },
];
export const KINDS: Record<Kind, string> = {
  aadhaar: "Aadhaar number", pan: "PAN", phone: "Phone number", email: "Email address", card: "Payment card",
};
export const CHECKS: Record<string, string> = {
  injection: "Prompt injection", jailbreak: "Jailbreak", data_extraction: "Data extraction",
  prompt_leak: "System prompt leak", personal_data: "Personal data", model: "Model access",
  limits: "Size limits", disclosure: "AI disclosure", custom: "Custom rule",
};
const ATTACKS = ["injection", "jailbreak", "data_extraction", "prompt_leak"];

export const START: PolicyDraft = {
  frameworks: ["owasp-llm", "rbi-free-ai", "dpdp"],
  denied: ["deepseek-chat"],
  mask: ["aadhaar", "pan", "phone", "email", "card"],
  own: [{ phrase: "guaranteed returns", action: "block" }],
  threshold: 0.8,
};

export function toYaml(draft: PolicyDraft): string {
  return stringify({
    name: "production",
    frameworks: draft.frameworks,
    models: { allow: ["*"], deny: draft.denied },
    personal_data: { mask: draft.mask },
    custom_rules: draft.own.map(({ phrase, action }) => ({ name: phrase, phrases: [phrase], action })),
    attack_threshold: draft.threshold,
  });
}

export type StepState = "pass" | "stop" | "change" | "note" | "off";
export interface Step {
  name: string;
  state: StepState;
  detail: string;
}

const covers = (draft: PolicyDraft, checks: string[]) =>
  draft.frameworks.some((id) => checks.some((check) => check in FRAMEWORKS[id].clauses));

/** What each stage did, in the order Kavach runs them. */
export function trace(verdict: Verdict, draft: PolicyDraft): Step[] {
  const fired = (check: string) => verdict.rules.find((rule) => rule.check === check);
  const attack = verdict.rules.find((rule) => ATTACKS.includes(rule.check));
  const seen = verdict.found[0];
  const own = fired("custom");
  const masked = fired("personal_data");
  const evidence = seen?.words.length ? `Matched ${seen.words.join(", ")}` : `Classifier ${seen?.confidence} confident`;

  return [
    fired("model")
      ? { name: "Model access", state: "stop", detail: "Model is on the deny list" }
      : { name: "Model access", state: "pass", detail: "Model is allowed" },
    attack
      ? { name: CHECKS[attack.check], state: "stop", detail: evidence }
      : seen
        ? { name: CHECKS[seen.check], state: "off", detail: "Detected, but no selected framework requires this check" }
        : covers(draft, ATTACKS)
          ? { name: "Attack detection", state: "pass", detail: "No attack found" }
          : { name: "Attack detection", state: "off", detail: "No selected framework requires it" },
    own
      ? { name: "Custom rules", state: own.action === "block" ? "stop" : "note", detail: `Matched “${own.clauses[0]}”` }
      : { name: "Custom rules", state: draft.own.length ? "pass" : "off", detail: draft.own.length ? "No match" : "None defined" },
    masked
      ? { name: "Personal data", state: "change", detail: "Replaced before sending, restored in the reply" }
      : verdict.action === "block"
        ? { name: "Personal data", state: "off", detail: "Skipped, request already blocked" }
        : covers(draft, ["personal_data"])
          ? { name: "Personal data", state: "pass", detail: "None found" }
          : { name: "Personal data", state: "off", detail: "No selected framework requires it" },
  ];
}

export interface Piece {
  text: string;
  mark: boolean;
}

export function split(text: string, pattern: RegExp | null): Piece[] {
  if (!pattern) return [{ text, mark: false }];
  const pieces: Piece[] = [];
  let last = 0;
  for (const match of text.matchAll(pattern)) {
    pieces.push({ text: text.slice(last, match.index), mark: false }, { text: match[0], mark: true });
    last = match.index + match[0].length;
  }
  pieces.push({ text: text.slice(last), mark: false });
  return pieces.filter((piece) => piece.text);
}

export function sentPieces({ text, verdict }: Decision): Piece[] {
  const own = verdict.rules.filter((r) => r.check === "custom").flatMap((r) => r.clauses);
  const words = verdict.action === "allow" ? [] : [...own, ...verdict.found.flatMap((f) => f.words)];
  const escaped = words.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  return split(text, escaped.length ? new RegExp(escaped.join("|"), "gi") : null);
}

export const seenPieces = (sees: string) => split(sees, /<[A-Z]+_\d+>/g);

export const toJsonl = (log: Decision[]) =>
  [...log].reverse().map(({ at, model, verdict }) => JSON.stringify({
    time: at.toISOString(), model, action: verdict.action, policy: verdict.version,
    rules: verdict.rules.map(({ id, clauses }) => ({ id, clauses })),
  })).join("\n");

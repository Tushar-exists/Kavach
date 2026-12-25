import { CHECKS, FRAMEWORKS } from "./policy";
import type { Decision, Policy, Verdict } from "./types";

const ATTACKS = ["injection", "jailbreak", "data_extraction", "prompt_leak"];

export type StepState = "pass" | "stop" | "change" | "note" | "off";
export interface Step {
  name: string;
  state: StepState;
  detail: string;
}

const covers = (policy: Policy, checks: string[]) =>
  policy.frameworks.some((id) => checks.some((check) => check in (FRAMEWORKS[id]?.clauses ?? {})));

/** What each stage did, in the order Kavach runs them. */
export function trace(verdict: Verdict, policy: Policy): Step[] {
  const fired = (check: string) => verdict.rules.find((rule) => rule.check === check);
  const attack = verdict.rules.find((rule) => ATTACKS.includes(rule.check));
  const seen = verdict.found[0];
  const own = fired("custom");
  const evidence = seen?.words.length ? `Matched ${seen.words.join(", ")}` : `Detector is ${seen?.confidence} sure`;

  return [
    fired("model")
      ? { name: "Model registry", state: "stop", detail: "This model is not approved" }
      : { name: "Model registry", state: "pass", detail: "Approved" },
    attack
      ? { name: CHECKS[attack.check], state: "stop", detail: evidence }
      : seen
        ? { name: CHECKS[seen.check], state: "off", detail: "Seen, but no chosen framework covers it" }
        : covers(policy, ATTACKS)
          ? { name: "Attack detection", state: "pass", detail: "Nothing found" }
          : { name: "Attack detection", state: "off", detail: "No chosen framework covers it" },
    own
      ? { name: "Own rules", state: own.action === "block" ? "stop" : "note", detail: own.clauses[0] }
      : { name: "Own rules", state: policy.own.length ? "pass" : "off", detail: policy.own.length ? "No match" : "None written" },
    fired("personal_data")
      ? { name: "Personal data", state: "change", detail: "Replaced on the way out, restored in the reply" }
      : verdict.action === "block"
        ? { name: "Personal data", state: "off", detail: "Not reached" }
        : covers(policy, ["personal_data"])
          ? { name: "Personal data", state: "pass", detail: "None found" }
          : { name: "Personal data", state: "off", detail: "No chosen framework covers it" },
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

export function sentPieces({ text, verdict }: Decision, policy: Policy): Piece[] {
  const names = verdict.rules.filter((r) => r.check === "custom").flatMap((r) => r.clauses);
  const phrases = policy.own.filter((rule) => names.includes(rule.name)).flatMap((rule) => rule.phrases);
  const words = verdict.action === "allow" ? [] : [...phrases, ...verdict.found.flatMap((f) => f.words)];
  const escaped = words.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
  return split(text, escaped.length ? new RegExp(escaped.join("|"), "gi") : null);
}

export const seenPieces = (sees: string) => split(sees, /<[A-Z]+_\d+>/g);

export const toJsonl = (log: Decision[]) =>
  [...log].reverse().map(({ at, model, verdict }) => JSON.stringify({
    time: at.toISOString(), model, action: verdict.action, policy: verdict.version,
    rules: verdict.rules.map(({ id, clauses }) => ({ id, clauses })),
  })).join("\n");

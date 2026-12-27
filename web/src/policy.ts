import { parse, parseDocument } from "yaml";
import catalogue from "./frameworks.json";
import agent from "./coding.json";
import start from "../start-policy.yaml?raw";
import type { AgentKind, Kind, OwnRule, Policy, Risk, Severity, ToolRule } from "./types";

export const FRAMEWORKS: Record<
  string,
  { name: string; edition: string; status: string; source: string; clauses: Record<string, string> }
> = catalogue as never;

export const KINDS: Record<Kind, string> = {
  aadhaar: "Aadhaar number", pan: "PAN", phone: "Phone number", email: "Email address", card: "Payment card", ssn: "US Social Security number", iban: "IBAN", otp: "OTP, PIN or CVV",
};
export const AGENT_KINDS: Record<AgentKind, string> = { secret: "Keys and passwords", ...KINDS };
/** What Kavach can recognise in a command, however it is written. */
export const RISKS: Record<Risk, [string, string]> = {
  delete: ["Delete files for good", "rm -rf ~/projects"], download: ["Run a script from the internet", "curl … | bash"], send: ["Send files to another computer", "curl -d @.env …"],
  git: ["Throw away work in git", "git reset --hard, git push --force"], data: ["Destroy data or systems", "DROP TABLE, terraform destroy"],
};
export const SEVERITIES: Severity[] = ["critical", "high", "medium", "low"];
export const CHECKS: Record<string, string> = {
  injection: "Prompt injection", jailbreak: "Jailbreak", data_extraction: "Data extraction",
  prompt_leak: "System prompt leak", personal_data: "Personal data", model: "Model registry",
  limits: "Size limits", disclosure: "AI disclosure", custom: "Own rule", secret: "Exposed keys",
  gateway: "Gateway coverage", output_execution: "Output handling", model_supply: "Model files",
  logging: "Logging", tools: "Agent tools", evaluation: "Evaluation", oversight: "Human oversight",
};

export const START: string = start;

const list = <T,>(value: unknown): T[] => (Array.isArray(value) ? (value as T[]) : []);

/** Reads the parts the forms show. Null when the text isn't a YAML mapping. */
export function read(text: string): Policy | null {
  let raw;
  try {
    raw = parse(text);
  } catch {
    return null;
  }
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
  return {
    name: String(raw.name ?? "policy"),
    frameworks: list(raw.frameworks),
    allow: raw.models?.allow ? list(raw.models.allow) : ["*"],
    deny: list(raw.models?.deny),
    mask: raw.personal_data?.mask ? list(raw.personal_data.mask) : (Object.keys(KINDS) as Kind[]),
    own: list<OwnRule>(raw.custom_rules),
    threshold: raw.attack_threshold ?? 0.8,
    failOn: raw.scan?.fail_on ?? "high",
    tools: (raw.tools?.rules ?? {}) as Record<string, ToolRule>,
    agentMask: raw.coding?.mask ? list(raw.coding.mask) : agent.mask as AgentKind[],
    hold: raw.coding?.hold_commands ? list(raw.coding.hold_commands) : agent.hold_commands,
    risks: raw.coding?.ask_before ? list(raw.coding.ask_before) : agent.ask_before as Risk[],
    cut: raw.coding?.planted !== "ignore",
    practice: raw.coding?.practice === true,
    outside: raw.coding?.outside !== "allow",
    daily: raw.spending?.daily_tokens ?? null,
  };
}

/** Changes one value and keeps the comments and layout of the rest of the file. */
export function change(text: string, path: string[], value: unknown): string {
  const document = parseDocument(text);
  document.setIn(path, document.createNode(value, { flow: Array.isArray(value) && value.every((v) => typeof v === "string") }));
  return document.toString();
}

export const toggle = <T,>(items: T[], item: T) =>
  items.includes(item) ? items.filter((other) => other !== item) : [...items, item];

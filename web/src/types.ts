export type Severity = "low" | "medium" | "high" | "critical";
export type Kind = "aadhaar" | "pan" | "phone" | "email" | "card" | "ssn" | "iban" | "otp";
export type AgentKind = Kind | "secret";
export type Risk = "delete" | "download" | "send" | "git" | "data";
export type Files = Record<string, string>;

export type ToolAction = "allow" | "ask" | "deny";
export interface ToolRule {
  action?: ToolAction;
  from_user?: string[];
  personal_data?: Kind[];
}
export interface Tool {
  name: string;
  path: string;
  line: number;
  arguments: string[];
  listed: boolean;
}
export interface OwnRule {
  name: string;
  phrases: string[];
  action?: "block" | "flag";
}

/** The parts of policy.yaml that the console edits. Anything else in the file is left as it is. */
export interface Policy {
  name: string;
  frameworks: string[];
  allow: string[];
  deny: string[];
  mask: Kind[];
  own: OwnRule[];
  threshold: number;
  failOn: Severity;
  tools: Record<string, ToolRule>;
  /** For Claude Code, Codex and other agents that connect with a key. */
  agentMask: AgentKind[];
  /** Kinds of command to ask about, and your own patterns. */
  risks: Risk[];
  hold: string[];
  /** Whether orders planted in what an agent reads are cut out. */
  cut: boolean;
  /** Whether made-up commands are asked about now and then. */
  practice: boolean;
  outside: boolean;
  /** Tokens a day for each agent and app. Null is no limit. */
  daily: number | null;
}

export interface Finding {
  path: string;
  line: number;
  rule: string;
  detail: string;
  severity: Severity;
  clauses: string[];
}

export interface Component {
  kind: "model" | "provider" | "framework" | "store" | "tool server";
  name: string;
  path: string;
  line: number;
  approved: boolean | null;
}

export interface Report {
  policy: string;
  fail_on: Severity;
  ready: boolean;
  files: number;
  accepted: number;
  unread: string[];
  findings: Finding[];
  components: Component[];
  tools: Tool[];
  rules: Record<string, { title: string; check: string; severity: Severity; why: string; fix: string }>;
  html: string;
  sarif: string;
}

export interface Project {
  name: string;
  files: Files;
  /** Its folder, when it's open in the app. */
  path?: string;
  report: Report;
  /** The rules the project brought in its own policy.yaml. */
  own?: string;
}

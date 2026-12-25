export type Action = "allow" | "mask" | "flag" | "block";
export type Severity = "low" | "medium" | "high" | "critical";
export type Kind = "aadhaar" | "pan" | "phone" | "email" | "card";
export type Files = Record<string, string>;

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
  rules: Record<string, { title: string; check: string; severity: Severity; why: string; fix: string }>;
  html: string;
  sarif: string;
}

export interface Project {
  name: string;
  files: Files;
  report: Report;
}

export interface Verdict {
  action: Action;
  sees: string | null;
  found: { check: string; words: string[]; confidence: string | null }[];
  rules: { id: string; check: string; action: Action; clauses: string[] }[];
  version: string;
  ms: number;
}

export interface Decision {
  id: number;
  at: Date;
  text: string;
  model: string;
  verdict: Verdict;
}

export interface Score {
  id: string;
  name: string;
  language: "en" | "hi" | "hinglish";
  hits: number;
  total: number;
}

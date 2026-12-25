export type Framework = "owasp-llm" | "rbi-free-ai" | "eu-ai-act" | "dpdp";
export type Action = "allow" | "mask" | "flag" | "block";
export type Kind = "aadhaar" | "pan" | "phone" | "email" | "card";

export interface OwnRule {
  phrase: string;
  action: "block" | "flag";
}

export interface PolicyDraft {
  frameworks: Framework[];
  denied: string[];
  mask: Kind[];
  own: OwnRule[];
  threshold: number;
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

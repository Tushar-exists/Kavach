export type Framework = "owasp-llm" | "rbi-free-ai" | "eu-ai-act" | "dpdp";
export type Action = "allow" | "mask" | "flag" | "block";

export interface OwnRule {
  phrase: string;
  action: "block" | "flag";
}

export interface PolicyDraft {
  frameworks: Framework[];
  denied: string[];
  own: OwnRule[];
}

export interface Verdict {
  action: Action;
  sees: string | null;
  found: { check: string; words: string[] }[];
  rules: { id: string; check: string; clauses: string[] }[];
  version: string;
  ms: number;
}

export interface Throw {
  id: number;
  text: string;
  verdict: Verdict;
}

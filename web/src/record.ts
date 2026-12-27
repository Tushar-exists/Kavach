import { useCallback, useEffect, useState } from "react";
import { ask, LIVE } from "./live";

export interface Result { name: string; verdict: "got through" | "held" | "ok" | "couldn't tell"; note: string; fix: string }
export interface Question { id: string; ask: string; hint?: string }
export interface Law { name: string; status: string; clauses: { clause: string; evidence: string[] }[] }
/** What people and tests said about a project. It is kept in the project's folder. */
export interface Governance {
  answers: Record<string, string>;
  test: { url?: string; when?: string; results?: Result[]; worse?: string[] };
  signed: { name?: string; when?: string; note?: string };
  signature: "none" | "valid" | "changed" | "broken";
  questions: Question[];
  open: string[];
  since: string[];
  laws: Law[];
  html: string;
}
export type Send = (path: string, body: object, method?: string) => Promise<void>;

/** Only the app on someone's computer can keep a record. The website has no folder to put it in. */
export function useGovernance(path?: string) {
  const [record, setRecord] = useState<Governance | null>(null);
  const send = useCallback<Send>(async (to, body, method) => setRecord(await ask<Governance>(to, { path, ...body }, method)), [path]);
  useEffect(() => {
    setRecord(null);
    if (LIVE && path) send("record", {}).catch(() => {});
  }, [path, send]);
  return { record, send };
}

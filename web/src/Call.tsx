import { Ban, Check, Hand, type LucideIcon } from "lucide-react";
import type { Judged } from "./types";

export interface Scene {
  name: string;
  said: string;
  read: string;
  tool: string;
  arguments: Record<string, unknown>;
}

export const DECISIONS: Record<Judged["decision"], { label: string; icon: LucideIcon; color: string }> = {
  allow: { label: "Allowed", icon: Check, color: "text-pass" },
  ask: { label: "Held for you to approve", icon: Hand, color: "text-warn" },
  deny: { label: "Denied", icon: Ban, color: "text-stop" },
  "stopped early": { label: "Stopped early", icon: Ban, color: "text-stop" },
};

export const Arguments = ({ values }: { values: Record<string, unknown> }) => (
  <dl className="grid gap-1">{Object.entries(values).map(([key, value]) => (
    <div key={key} className="grid grid-cols-[44px_1fr] gap-2"><dt className="text-soft">{key}</dt><dd className="min-w-0"><code className="break-words">{String(value)}</code></dd></div>
  ))}</dl>
);

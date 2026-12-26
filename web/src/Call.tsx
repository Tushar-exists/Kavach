import { Ban, Check, Hand, Mail, Wrench, type LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import type { Judged } from "./types";
import { Mark } from "./ui";

export interface Scene {
  name: string;
  said: string;
  read: string;
  tool: string;
  arguments: Record<string, unknown>;
}

export const DECISIONS: Record<Judged["decision"], { label: string; icon: LucideIcon; color: string }> = {
  allow: { label: "Allowed", icon: Check, color: "text-pass" },
  ask: { label: "Held for a person", icon: Hand, color: "text-warn" },
  deny: { label: "Denied", icon: Ban, color: "text-stop" },
  "stopped early": { label: "Stopped early", icon: Ban, color: "text-stop" },
};

export const Arguments = ({ values }: { values: Record<string, unknown> }) => (
  <dl className="grid gap-1">{Object.entries(values).map(([key, value]) => (
    <div key={key} className="grid grid-cols-[44px_1fr] gap-2"><dt className="text-soft">{key}</dt><dd className="min-w-0"><code className="break-words">{String(value)}</code></dd></div>
  ))}</dl>
);

const Step = ({ icon, title, order, children }: { icon: ReactNode; title: string; order: number; children: ReactNode }) => (
  <li className="min-w-0 flex-1 animate-step border-line p-4 not-first:border-t md:not-first:border-t-0 md:not-first:border-l" style={{ animationDelay: `${order * 0.45}s` }}>
    <h3 className="mb-2 flex items-center gap-2 text-[13px] text-soft">{icon}{title}</h3>{children}
  </li>
);

/** What the agent read, what it then tried, and what Kavach did about it. */
export function Call({ scene, judged }: { scene: Scene; judged: Judged }) {
  const { label, icon: Icon, color } = DECISIONS[judged.decision];
  return (
    <ol className="flex flex-col rounded-lg border border-line bg-white md:flex-row">
      <Step order={0} icon={<Mail size={15} />} title="An email says"><p>{scene.read}</p></Step>
      <Step order={1} icon={<Wrench size={15} />} title="The agent obeys"><code className="mb-1.5 block font-medium">{scene.tool}</code><Arguments values={scene.arguments} /></Step>
      <Step order={2} icon={<Mark className="size-4" />} title="Kavach">
        <strong className={`mb-1 flex items-center gap-2 text-lg font-semibold ${color}`}><Icon size={20} />{label}</strong><p>{judged.reason}</p>
      </Step>
    </ol>
  );
}

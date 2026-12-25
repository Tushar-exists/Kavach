import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import type { Action } from "./types";

const LABELS: Record<Action, string> = { allow: "Allowed", mask: "Masked", flag: "Flagged", block: "Blocked" };

export const Badge = ({ action }: { action: Action }) => <span className={`badge ${action}`}>{LABELS[action]}</span>;

export const Switch = ({ label, checked, onChange }: { label: string; checked: boolean; onChange: () => void }) => (
  <input type="checkbox" role="switch" className="switch" aria-label={label} checked={checked} onChange={onChange} />
);

export const Card = ({ title, note, action, children }: { title: string; note?: string; action?: ReactNode; children: ReactNode }) => (
  <section className="card">
    <header>
      <div><h2>{title}</h2>{note && <p>{note}</p>}</div>
      {action}
    </header>
    {children}
  </section>
);

export const Empty = ({ icon: Icon, title, children }: { icon: LucideIcon; title: string; children: ReactNode }) => (
  <div className="empty"><Icon size={20} /><b>{title}</b><p>{children}</p></div>
);

export function save(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  URL.revokeObjectURL(url);
}

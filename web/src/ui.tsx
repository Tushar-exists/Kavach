import type { LucideIcon } from "lucide-react";
import { Component, type ReactNode } from "react";
import type { Action, Severity } from "./types";

const ACTIONS: Record<Action, string> = { allow: "Allowed", mask: "Masked", flag: "Flagged", block: "Blocked" };

export const Outcome = ({ action }: { action: Action }) => <span className={`tag ${action}`}>{ACTIONS[action]}</span>;

/** Bars as well as colour, so severity doesn't depend on telling red from amber. */
export const Level = ({ severity }: { severity: Severity }) => (
  <span className={`level ${severity}`}><i /><i /><i /><i />{severity[0].toUpperCase() + severity.slice(1)}</span>
);

export const Switch = ({ label, checked, onChange }: { label: string; checked: boolean; onChange: () => void }) => (
  <input type="checkbox" role="switch" className="switch" aria-label={label} checked={checked} onChange={onChange} />
);

export const Section = ({ title, note, action, children }: { title: string; note?: ReactNode; action?: ReactNode; children: ReactNode }) => (
  <section className="section">
    <header><div><h2>{title}</h2>{note && <p>{note}</p>}</div>{action}</header>
    {children}
  </section>
);

export const Empty = ({ icon: Icon, title, children }: { icon: LucideIcon; title: string; children: ReactNode }) => (
  <div className="empty"><Icon size={18} /><b>{title}</b><p>{children}</p></div>
);

export const Mark = () => (
  <svg className="mark" viewBox="-1 -1.1 2 2.3" aria-hidden="true">
    <path d="M0-1C.3-.83.62-.75.86-.74V-.04C.86.5.46.86 0 1.06-.46.86-.86.5-.86-.04V-.74C-.62-.75-.3-.83 0-1Z" />
  </svg>
);

export function save(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  URL.revokeObjectURL(url);
}

/** Without WebGL the 3D scene throws, which would otherwise unmount the whole console. */
export class Fallback extends Component<{ to: ReactNode; children: ReactNode }, { failed: boolean }> {
  state = { failed: false };
  static getDerivedStateFromError = () => ({ failed: true });
  render = () => (this.state.failed ? this.props.to : this.props.children);
}

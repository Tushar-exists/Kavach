import { X, type LucideIcon } from "lucide-react";
import { useEffect, type ButtonHTMLAttributes, type ReactNode } from "react";
import type { Severity } from "./types";

const BUTTON = "inline-flex h-9 items-center justify-center gap-2 rounded-md font-medium whitespace-nowrap transition-colors duration-100";
const LOOKS = {
  main: `${BUTTON} bg-ink text-white enabled:hover:bg-[#2c3b3f]`,
  plain: `${BUTTON} border border-line bg-white enabled:hover:bg-wash`,
  quiet: `${BUTTON} text-soft enabled:hover:bg-wash enabled:hover:text-ink`,
};
export type Look = keyof typeof LOOKS;
export const look = (name: Look = "plain") => `${LOOKS[name].replaceAll("enabled:", "")} px-3.5`;

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  look?: Look;
  icon?: LucideIcon;
}
export const Button = ({ look: name = "plain", icon: Icon, children, className = "", ...rest }: ButtonProps) => (
  <button type="button" className={`${LOOKS[name]} ${children ? "px-3.5" : "w-9 shrink-0"} ${className}`} {...rest}>{Icon && <Icon size={16} />}{children}</button>
);

export const Section = ({ title, note, action, children }: { title: string; note?: ReactNode; action?: ReactNode; children: ReactNode }) => (
  <section className="mt-10 first:mt-0">
    <header className="mb-3 flex flex-wrap items-end justify-between gap-3">
      <div><h2 className="text-base font-semibold">{title}</h2>{note && <p className="max-w-[70ch] text-soft">{note}</p>}</div>{action}
    </header>
    {children}
  </section>
);

/** A row of choices where one is on. */
export function Choice<T extends string>({ label, options, value, onChange }: { label: string; options: readonly (readonly [T, ReactNode])[]; value: T; onChange: (value: T) => void }) {
  return (
    <div role="group" aria-label={label} className="inline-flex max-w-full overflow-x-auto rounded-md bg-wash p-0.5">
      {options.map(([id, name]) => (
        <button key={id} type="button" aria-pressed={id === value} onClick={() => onChange(id)}
          className="h-8 rounded px-3 whitespace-nowrap text-soft transition-colors duration-100 hover:text-ink aria-pressed:bg-white aria-pressed:font-medium aria-pressed:text-ink aria-pressed:shadow-[0_0_0_1px_var(--color-line)]">{name}</button>
      ))}
    </div>
  );
}

export const TONES = { stop: "bg-stop/8 text-stop", warn: "bg-warn/10 text-warn", pass: "bg-pass/10 text-pass", safe: "bg-safe text-white", idle: "bg-wash text-soft" };
export type Tone = keyof typeof TONES;
export const Tag = ({ tone, icon: Icon, children }: { tone: Tone; icon?: LucideIcon; children: ReactNode }) => (
  <span className={`inline-flex h-6 items-center gap-1.5 rounded px-2 text-[13px] font-medium whitespace-nowrap ${TONES[tone]}`}>{Icon && <Icon size={14} />}{children}</span>
);

const HEAT: Record<Severity, [number, string]> = { critical: [4, "bg-stop"], high: [3, "bg-stop"], medium: [2, "bg-warn"], low: [1, "bg-soft"] };
/** Bars as well as colour, so severity doesn't depend on telling red from amber. */
export const Level = ({ severity }: { severity: Severity }) => (
  <span className="inline-flex items-center gap-2 whitespace-nowrap">
    <span className="flex items-end gap-[2px]" aria-hidden="true">{[1, 2, 3, 4].map((n) => <i key={n} style={{ height: 3 + n * 2.5 }} className={`w-[3px] rounded-[1px] ${n <= HEAT[severity][0] ? HEAT[severity][1] : "bg-line"}`} />)}</span>
    {severity[0].toUpperCase() + severity.slice(1)}
  </span>
);

export const Meter = ({ part, whole }: { part: number; whole: number }) => (
  <span className="flex items-center gap-3"><span className="h-1.5 w-20 overflow-hidden rounded-full bg-line sm:w-28"><i className="block h-full rounded-full bg-safe" style={{ width: `${(100 * part) / whole}%` }} /></span><code>{part}/{whole}</code></span>
);

export const Switch = ({ label, checked, onChange }: { label: string; checked: boolean; onChange: () => void }) => (
  <input type="checkbox" role="switch" aria-label={label} checked={checked} onChange={onChange}
    className="relative h-5 w-9 shrink-0 cursor-pointer appearance-none rounded-full bg-[#b9c5c7] transition-colors duration-150 before:absolute before:top-0.5 before:left-0.5 before:size-4 before:rounded-full before:bg-white before:transition-transform before:duration-150 checked:bg-ink checked:before:translate-x-4" />
);

export const Empty = ({ icon: Icon, title, children }: { icon: LucideIcon; title: string; children?: ReactNode }) => (
  <div className="flex flex-col items-center gap-1 rounded-lg border border-dashed border-line px-6 py-12 text-center"><Icon size={22} className="mb-2 text-soft" /><b className="font-semibold">{title}</b><div className="text-soft">{children}</div></div>
);

/** Opens beside the list, so the reader keeps their place in it. */
export function Drawer({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  useEffect(() => {
    const close = (event: KeyboardEvent) => { if (event.key === "Escape") onClose(); };
    addEventListener("keydown", close);
    return () => removeEventListener("keydown", close);
  }, [onClose]);
  return (
    <aside role="dialog" aria-label={title} className="fixed inset-y-0 right-0 z-30 w-full max-w-[560px] animate-drawer overflow-y-auto border-l border-line bg-white shadow-[-12px_0_32px_rgb(23_35_38/0.08)]">
      <div className="sticky top-0 z-10 flex h-14 items-center justify-between border-b border-line bg-white pr-3 pl-6"><span className="truncate text-soft">{title}</span><Button look="quiet" icon={X} aria-label="Close" onClick={onClose} /></div>
      <div className="p-6">{children}</div>
    </aside>
  );
}

export const More = ({ title, children }: { title: string; children: ReactNode }) => (
  <details className="group border-t border-line py-3"><summary className="flex justify-between font-medium">{title}<span className="text-soft transition-transform duration-150 group-open:rotate-45">+</span></summary><div className="pt-2 text-soft">{children}</div></details>
);

export const Mark = ({ className = "size-6" }: { className?: string }) => (
  <svg className={`fill-safe ${className}`} width="24" height="24" viewBox="-1 -1.1 2 2.3" aria-hidden="true"><path d="M0-1C.3-.83.62-.75.86-.74V-.04C.86.5.46.86 0 1.06-.46.86-.86.5-.86-.04V-.74C-.62-.75-.3-.83 0-1Z" /></svg>
);

export function save(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  URL.revokeObjectURL(url);
}

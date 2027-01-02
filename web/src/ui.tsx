import { Check, Copy, X, type LucideIcon } from "lucide-react";
import { motion } from "motion/react";
import { useEffect, useLayoutEffect, useRef, useState, type ButtonHTMLAttributes, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { SPRING } from "./motion";
import type { Severity } from "./types";

export const REPO = "https://github.com/Tushar-exists/Kavach";
export const SITE = "https://tushar-exists.github.io/Kavach";
/** Windows can block the small program pip makes, so there Python starts it. */
export const RUN = globalThis.navigator?.userAgent.includes("Windows") ? "python -m kavach" : "kavach";
export const INSTALL = `pip install ${SITE}/kavach-${__VERSION__}-py3-none-any.whl`;

const BUTTON = "inline-flex h-[36px] items-center justify-center gap-2 rounded-[9px] font-medium whitespace-nowrap transition-[background-color,box-shadow,scale,color,filter] duration-150 enabled:active:scale-[0.97]";
const LOOKS = {
  main: `${BUTTON} bg-ink text-white enabled:hover:bg-[#26383c]`,
  plain: `${BUTTON} bg-white shadow-control enabled:hover:bg-wash`,
  quiet: `${BUTTON} text-soft enabled:hover:bg-ink/5 enabled:hover:text-ink`,
};
export type Look = keyof typeof LOOKS;
export const look = (name: Look = "plain") => `${LOOKS[name].replaceAll("enabled:", "")} px-3.5`;

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  look?: Look;
  icon?: LucideIcon;
}
export const Button = ({ look: name = "plain", icon: Icon, children, className = "", ...rest }: ButtonProps) => (
  <button type="button" className={`${LOOKS[name]} ${children ? "px-3.5" : "w-[36px] shrink-0"} ${className}`} {...rest}>{Icon && <Icon size={16} />}{children}</button>
);

/** Says so for a moment after something was copied. */
export function useCopied() {
  const [copied, setCopied] = useState(false);
  useEffect(() => { if (!copied) return; const timer = setTimeout(() => setCopied(false), 1500); return () => clearTimeout(timer); }, [copied]);
  return { copied, copy: (text: string) => navigator.clipboard.writeText(text).then(() => setCopied(true), () => {}) };
}

/** One line for the terminal, with a button that copies it. */
export function Command({ children }: { children: string }) {
  const { copied: done, copy } = useCopied();
  return (
    <div className="flex w-full min-w-0 items-center gap-2 rounded-[10px] bg-wash py-1.5 pr-1.5 pl-4"><code tabIndex={0} className="min-w-0 flex-1 overflow-x-auto text-[13.5px]! whitespace-nowrap [scrollbar-width:none]">{children}</code>
      <Button look="quiet" icon={done ? Check : Copy} aria-label={done ? "Copied" : `Copy ${children}`} onClick={() => copy(children)} /></div>
  );
}

export const PageHead = ({ title, note, children }: { title: ReactNode; note?: ReactNode; children?: ReactNode }) => (
  <header className="mb-6 flex flex-wrap items-end justify-between gap-x-8 gap-y-4">
    <div><h1 className="text-[28px] leading-9 font-semibold tracking-[-0.032em]">{title}</h1>{note && <p className="mt-1 max-w-[64ch] text-[15px] leading-6 text-soft">{note}</p>}</div>
    {children && <div className="flex max-w-full min-w-0 flex-wrap items-center gap-2">{children}</div>}
  </header>
);

/** A row of choices where one is on. The white thumb slides to it. */
export function Choice<T extends string>({ label, options, value, onChange }: { label: string; options: readonly (readonly [T, ReactNode])[]; value: T; onChange: (value: T) => void }) {
  const group = useRef<HTMLDivElement>(null);
  const [thumb, setThumb] = useState<[number, number] | null>(null);
  const measure = () => {
    const on = group.current?.querySelector<HTMLElement>("[aria-pressed=true]");
    setThumb((old) => (!on ? null : old?.[0] === on.offsetLeft && old[1] === on.offsetWidth ? old : [on.offsetLeft, on.offsetWidth]));
  };
  useLayoutEffect(measure);
  useEffect(() => {
    const watch = new ResizeObserver(measure);
    for (const button of group.current?.querySelectorAll("button") ?? []) watch.observe(button);
    return () => watch.disconnect();
  }, [options.length]);
  return (
    <div ref={group} role="group" aria-label={label} className="relative inline-flex max-w-full overflow-x-auto rounded-[10px] bg-ink/6 p-[3px]">
      {thumb && <i className="absolute inset-y-[3px] left-0 rounded-[7px] bg-white shadow-control transition-[translate,width] duration-300 ease-spring" style={{ translate: `${thumb[0]}px 0`, width: thumb[1] }} />}
      {options.map(([id, name]) => (
        <button key={id} type="button" aria-pressed={id === value} onClick={() => onChange(id)}
          className="relative h-[30px] rounded-[7px] px-3 whitespace-nowrap text-soft transition-colors duration-150 hover:text-ink aria-pressed:font-medium aria-pressed:text-ink">{name}</button>
      ))}
    </div>
  );
}

export const TONES = { stop: "bg-stop/9 text-[#b81f13]", warn: "bg-amber/15 text-warn", pass: "bg-pass/9 text-pass", safe: "bg-safe/10 text-safe", idle: "bg-ink/5 text-ink" };
export type Tone = keyof typeof TONES;
export const Tag = ({ tone, icon: Icon, children }: { tone: Tone; icon?: LucideIcon; children: ReactNode }) => (
  <span className={`inline-flex h-6 items-center gap-1.5 rounded-full px-2.5 text-[13px] font-medium whitespace-nowrap ${TONES[tone]}`}>{Icon && <Icon size={13} strokeWidth={2.4} />}{children}</span>
);

export const capital = (word: string) => word[0].toUpperCase() + word.slice(1);
const HEAT: Record<Severity, [number, string]> = { critical: [4, "bg-fatal"], high: [3, "bg-stop"], medium: [2, "bg-amber"], low: [1, "bg-soft"] };
/** Bars as well as colour, so severity doesn't depend on telling red from amber. */
export const Level = ({ severity }: { severity: Severity }) => (
  <span className="inline-flex items-center gap-2 whitespace-nowrap">
    <span className="flex items-end gap-[2px]" aria-hidden="true">{[1, 2, 3, 4].map((n) => <i key={n} style={{ height: 3 + n * 2.5 }} className={`w-[3px] rounded-[1px] ${n <= HEAT[severity][0] ? HEAT[severity][1] : "bg-ink/12"}`} />)}</span>
    {capital(severity)}
  </span>
);

export const Switch = ({ label, checked, onChange }: { label: string; checked: boolean; onChange: () => void }) => (
  <input type="checkbox" role="switch" aria-label={label} checked={checked} onChange={onChange}
    className="relative h-[22px] w-[38px] shrink-0 cursor-pointer appearance-none rounded-full bg-ink/20 transition-colors duration-200 before:absolute before:top-[3px] before:left-[3px] before:size-4 before:rounded-full before:bg-white before:shadow-[0_1px_2px_rgb(19_28_30/0.3)] before:transition-[translate] before:duration-300 before:ease-spring checked:bg-safe checked:before:translate-x-4" />
);

export const Empty = ({ icon: Icon, title, children }: { icon: LucideIcon; title: string; children?: ReactNode }) => (
  <div className="flex flex-col items-center gap-1 rounded-[14px] bg-wash px-6 py-14 text-center"><span className="card mb-3 grid size-11 place-items-center"><Icon size={20} /></span><b className="font-semibold">{title}</b><div className="text-soft">{children}</div></div>
);

/** Opens beside the list, so the reader keeps their place in it. */
export function Drawer({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  useEffect(() => {
    const close = (event: KeyboardEvent) => { if (event.key === "Escape") onClose(); };
    addEventListener("keydown", close);
    return () => removeEventListener("keydown", close);
  }, [onClose]);
  return createPortal(
    <motion.aside initial={{ x: "105%" }} animate={{ x: 0 }} exit={{ x: "105%" }} transition={{ ...SPRING, stiffness: 300 }} role="dialog" aria-label={title} className="fixed inset-y-0 right-0 z-30 w-full max-w-[560px] overflow-y-auto bg-white shadow-float md:inset-y-4 md:right-4 md:rounded-2xl">
      <div className="sticky top-0 z-10 flex h-14 items-center justify-between border-b border-line bg-white pr-3 pl-6"><span className="truncate text-soft">{title}</span><Button look="quiet" icon={X} aria-label="Close" onClick={onClose} /></div>
      <div className="p-6">{children}</div>
    </motion.aside>,
    document.body,
  );
}

export const More = ({ title, children }: { title: string; children: ReactNode }) => (
  <details className="group border-line py-3 not-first:border-t"><summary className="flex justify-between font-medium">{title}<span className="text-soft transition-transform duration-200 group-open:rotate-45">+</span></summary><div className="pt-2 text-soft">{children}</div></details>
);

/** The two halves of the shield, left and right. */
export const PLATES = ["M0-1V1.06C-.46.86-.86.5-.86-.04V-.74C-.62-.75-.3-.83 0-1Z", "M0-1V1.06C.46.86.86.5.86-.04V-.74C.62-.75.3-.83 0-1Z"];
/** Two plates that meet at a ridge. */
export const Mark = ({ className = "size-6" }: { className?: string }) => (
  <svg className={className} width="24" height="24" viewBox="-1 -1.1 2 2.3" aria-hidden="true"><path fill="#08717c" d={PLATES[1]} stroke="#08717c" strokeWidth="0.01" /><path fill="#5fc9d2" d={PLATES[0]} /></svg>
);

export function save(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  Object.assign(document.createElement("a"), { href: url, download: name }).click();
  URL.revokeObjectURL(url);
}

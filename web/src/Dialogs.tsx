import { FolderOpen, GitBranch, KeyRound, Lock, Search, type LucideIcon } from "lucide-react";
import { motion } from "motion/react";
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { fromFolder, fromGitHub, repository } from "./source";
import { SPRING } from "./motion";
import type { Files } from "./types";
import { Button } from "./ui";

function Modal({ label, onClose, children, top }: { label: string; onClose: () => void; children: ReactNode; top?: boolean }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => { if (!dialog.current?.open) dialog.current?.showModal(); }, []);
  return (
    <motion.dialog ref={dialog} aria-label={label} onCancel={(e) => { e.preventDefault(); onClose(); }} initial={{ opacity: 0, scale: 0.94, y: 14, "--shade": 0 } as never} animate={{ opacity: 1, scale: 1, y: 0, "--shade": 1 } as never} exit={{ opacity: 0, scale: 0.97, y: 6, "--shade": 0, transition: { duration: 0.15 } } as never} transition={SPRING} onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
      className={`w-[calc(100%-32px)] max-w-[520px] rounded-2xl bg-white shadow-float ${top ? "mt-[14vh]" : ""}`}>{children}</motion.dialog>
  );
}

export function ScanDialog({ ready, onOpen, onClose }: { ready: boolean; onOpen: (name: string, files: Files) => Promise<void>; onClose: () => void }) {
  const [input, setInput] = useState("");
  const [token, setToken] = useState("");
  const [secret, setSecret] = useState(false);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const folder = useRef<HTMLInputElement>(null);

  async function run(open: () => Promise<{ name: string; files: Files }>) {
    setError("");
    try {
      const { name, files } = await open();
      setNote("Scanning");
      await onOpen(name, files);
      onClose();
    } catch (problem) {
      setError((problem as Error).message);
    }
    setNote("");
  }

  function connect(event: FormEvent) {
    event.preventDefault();
    const repo = repository(input);
    if (!repo) return setError("Enter a repository as owner/name, or paste its GitHub link.");
    setNote("Asking GitHub");
    run(async () => ({ name: repo, files: await fromGitHub(repo, token.trim(), setNote) }));
  }

  return (
    <Modal label="Scan a project" onClose={onClose}>
      <form className="grid gap-4 p-6" onSubmit={connect}>
        <div><h2 className="text-xl font-semibold">Scan a project</h2></div>
        <label className="field flex h-11 items-center gap-3"><GitBranch size={18} className="text-soft" /><input autoFocus className="w-full outline-none" value={input} onChange={(e) => setInput(e.target.value)} placeholder="github.com/owner/repository" aria-label="GitHub repository" spellCheck={false} /></label>
        {secret
          ? <label className="field flex h-11 items-center gap-3"><KeyRound size={18} className="text-soft" /><input type="password" className="w-full outline-none" value={token} onChange={(e) => setToken(e.target.value)} placeholder="Read-only access token" aria-label="GitHub access token" autoComplete="off" /></label>
          : <button type="button" className="justify-self-start text-soft underline underline-offset-4 hover:text-ink" onClick={() => setSecret(true)}>It's private</button>}
        {error && <p role="alert" className="text-stop">{error}</p>}
        <div className="flex gap-2"><Button look="main" type="submit" className="flex-1" disabled={!ready || !!note}>{note || (ready ? "Scan" : "Starting")}</Button><Button icon={FolderOpen} disabled={!ready || !!note} onClick={() => folder.current?.click()}>Open a folder</Button></div>
        <p className="flex items-center gap-2 text-[13px] text-soft"><Lock size={14} />{ready ? "Your code stays in this browser" : "Getting ready. This takes about 20 seconds the first time."}</p>
        <input ref={folder} type="file" hidden {...{ webkitdirectory: "" }} onChange={(e) => { const chosen = e.target.files; if (chosen?.length) run(() => fromFolder(chosen)); }} />
      </form>
    </Modal>
  );
}

export interface Command {
  name: string;
  group: string;
  icon: LucideIcon;
  run: () => void;
}

export function Palette({ commands, onClose }: { commands: Command[]; onClose: () => void }) {
  const [query, setQuery] = useState("");
  const [at, setAt] = useState(0);
  const words = query.toLowerCase().split(/\s+/);
  const found = commands.filter((c) => words.every((w) => `${c.group} ${c.name}`.toLowerCase().includes(w))).slice(0, 9);
  const go = (command?: Command) => { if (command) { onClose(); command.run(); } };
  return (
    <Modal label="Search" onClose={onClose} top>
      <label className="flex h-14 items-center gap-3 border-b border-line px-4"><Search size={18} className="text-soft" />
        <input autoFocus className="w-full text-base outline-none" value={query} placeholder="Search pages and findings" aria-label="Search" onChange={(e) => { setQuery(e.target.value); setAt(0); }}
          onKeyDown={(e) => {
            if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); setAt((at + (e.key === "ArrowDown" ? 1 : found.length - 1)) % Math.max(1, found.length)); }
            if (e.key === "Enter") go(found[at]);
          }} /></label>
      <ul className="max-h-[420px] overflow-y-auto p-2">
        {found.map((command, index) => (
          <li key={command.group + command.name + index}><button className="relative isolate flex h-10 w-full items-center gap-3 px-3 text-left" onMouseMove={() => setAt(index)} onClick={() => go(command)}>{index === at && <motion.i layoutId="command" className="absolute inset-0 -z-10 rounded-[9px] bg-ink/6" transition={{ ...SPRING, stiffness: 700, damping: 45 }} />}<command.icon size={16} className="shrink-0 text-soft" /><span className="truncate">{command.name}</span><span className="ml-auto text-[13px] text-soft">{command.group}</span></button></li>
        ))}
        {!found.length && <li className="px-3 py-6 text-center text-soft">Nothing matches</li>}
      </ul>
    </Modal>
  );
}

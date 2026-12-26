import { Check, ChevronDown, Crosshair, Download, Plus, Trash2, Upload, X } from "lucide-react";
import { useRef, useState, type FormEvent, type ReactNode } from "react";
import { AGENT_KINDS, change, FRAMEWORKS, KINDS, SEVERITIES, toggle } from "../policy";
import published from "../results.json";
import type { AgentKind, Kind, Policy as PolicyValues, Project, Score, ToolAction, ToolRule } from "../types";
import { Button, capital, Choice, More, PageHead, save, Switch, Tag } from "../ui";
import type { Engine } from "../useEngine";

interface Props {
  text: string;
  policy: PolicyValues | null;
  error: string;
  project: Project;
  engine: Engine;
  onChange: (text: string) => void;
}

export default function Rules({ text, policy, error, project, engine, onChange }: Props) {
  const upload = useRef<HTMLInputElement>(null);
  const [view, setView] = useState<"form" | "file">("form");
  return (
    <>
      <PageHead title="Rules" note="One file, used by your project and your agents.">
        <Button icon={Upload} onClick={() => upload.current?.click()}>Upload</Button><Button look="main" icon={Download} onClick={() => save("policy.yaml", text)}>Download</Button>
      </PageHead>
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <Choice label="View" options={[["form", "Simple"], ["file", "YAML"]] as const} value={view} onChange={setView} />
        <input ref={upload} type="file" hidden accept=".yaml,.yml" onChange={async (e) => { const file = e.target.files?.[0]; if (file) onChange(await file.text()); e.target.value = ""; }} />
        <span role="status">{error && <Tag tone="stop">Has a mistake</Tag>}</span>
      </div>
      {error && <p role="alert" className="mb-4 text-stop">{error}</p>}
      {view === "form" && policy
        ? <Forms policy={policy} project={project} set={(path, value) => onChange(change(text, path, value))} />
        : <textarea className="block h-[480px] w-full resize-y rounded-[14px] bg-wash p-5 font-mono text-[12.5px] leading-5 outline-none focus:shadow-[inset_0_0_0_2px_var(--color-ink)]" value={text} onChange={(e) => onChange(e.target.value)} spellCheck={false} aria-label="Rules file" />}
      <Test key={text} text={text} engine={engine} />
    </>
  );
}

/** Closed, it says what is set. Open, it can be changed. */
const Row = ({ title, now, children }: { title: string; now: string; children: ReactNode }) => (
  <li className="border-line not-first:border-t"><details className="group">
    <summary className="flex h-14 items-center gap-6 px-5"><span className="shrink-0 font-medium">{title}</span><span className="ml-auto truncate text-soft group-open:invisible">{now}</span><ChevronDown size={16} className="shrink-0 text-soft transition-[rotate] duration-200 group-open:rotate-180" /></summary>
    <div className="px-5 pt-1 pb-6">{children}</div>
  </details></li>
);

const some = (items: string[], all: number) => (items.length === all ? "All" : items.length > 2 ? `${items.slice(0, 2).join(", ")} and ${items.length - 2} more` : items.join(", ") || "None");

function Kinds<T extends string>({ all, on, onChange }: { all: Record<T, string>; on: T[]; onChange: (next: T[]) => void }) {
  return <ul className="grid gap-x-10 sm:grid-cols-2">{(Object.keys(all) as T[]).map((kind) => <li key={kind} className="flex h-11 items-center justify-between">{all[kind]}<Switch label={all[kind]} checked={on.includes(kind)} onChange={() => onChange(toggle(on, kind))} /></li>)}</ul>;
}

function Forms({ policy, project, set }: { policy: PolicyValues; project: Project; set: (path: string[], value: unknown) => void }) {
  const waiting = project.report.tools.filter((t) => !t.listed && !(t.name in policy.tools));
  const tools: [string, ToolRule][] = [...Object.entries(policy.tools), ...waiting.map((t) => [t.name, { action: "ask" }] as [string, ToolRule])];
  return (
    <ul className="card" data-tour="rules">
      <Row title="Laws and standards" now={some(policy.frameworks.map((id) => FRAMEWORKS[id]?.name ?? id), 0)}>
        <ul>{Object.entries(FRAMEWORKS).map(([id, { name, status, source }]) => (
          <li key={id} className="flex items-center justify-between gap-4 py-2"><span><a className="underline-offset-4 hover:underline" href={source}>{name}</a><span className="block text-[13px] leading-[18px] text-soft">{status}</span></span><Switch label={name} checked={policy.frameworks.includes(id)} onChange={() => set(["frameworks"], toggle(policy.frameworks, id))} /></li>
        ))}</ul>
      </Row>
      <Row title="AI models" now={some(policy.allow, 0)}>
        <h3 className="mb-2 text-soft">Approved. A star matches anything.</h3><Patterns values={policy.allow} label="Approve a model" hint="gpt-5*" onChange={(values) => set(["models", "allow"], values)} />
        <h3 className="mt-5 mb-2 text-soft">Never allowed</h3><Patterns values={policy.deny} label="Block a model" hint="*-preview" onChange={(values) => set(["models", "deny"], values)} />
      </Row>
      <Row title="Coding agents" now={`${policy.hold.length} commands held`}>
        <h3 className="mb-2 text-soft">Commands to hold in Claude Code and Codex</h3><Patterns values={policy.hold} label="Hold a command" hint="npm publish" onChange={(values) => set(["coding", "hold_commands"], values)} />
        <h3 className="mt-5 mb-1 text-soft">Hide from their model</h3><Kinds all={AGENT_KINDS} on={policy.agentMask} onChange={(next: AgentKind[]) => set(["coding", "mask"], next)} />
      </Row>
      <Row title="Your own agents" now={`${tools.length} ${tools.length === 1 ? "tool" : "tools"}`}>
        <h3 className="mb-2 text-soft">What each tool may do. A tool that isn't here waits for a person.</h3>
        <ul>{tools.map(([name, rule]) => (
          <li key={name} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 py-2"><span><code className="font-medium">{name}</code>{rule.from_user?.length ? <span className="block text-[13px] text-soft">Only if the user typed "{rule.from_user.join('", "')}"</span> : null}</span>
            <Choice label={`Decision for ${name}`} options={[["allow", "Allow"], ["ask", "Ask"], ["deny", "Deny"]] as const} value={rule.action ?? "allow"} onChange={(action: ToolAction) => set(["tools", "rules", name], { ...rule, action })} /></li>
        ))}</ul>
      </Row>
      <Row title="Customer data" now={some(policy.mask.map((k) => KINDS[k]), Object.keys(KINDS).length)}>
        <h3 className="mb-1 text-soft">Hide from the model in your own app</h3><Kinds all={KINDS} on={policy.mask} onChange={(next: Kind[]) => set(["personal_data", "mask"], next)} />
      </Row>
      <Row title="Blocked phrases" now={some(policy.own.map((r) => r.name), 0)}>
        <ul>{policy.own.map((rule, index) => (
          <li key={rule.name + index} className="flex items-center gap-3 py-1.5"><span className="min-w-0"><span className="block">{rule.name}</span><span className="block truncate text-[13px] text-soft">{rule.phrases?.join(", ")}</span></span><Button look="quiet" className="ml-auto" icon={Trash2} aria-label={`Delete ${rule.name}`} onClick={() => set(["custom_rules"], policy.own.filter((r) => r !== rule))} /></li>
        ))}</ul>
        <NewRule onAdd={(rule) => set(["custom_rules"], [...policy.own, rule])} />
      </Row>
      <Row title="When to stop a release" now={`${capital(policy.failOn)} or worse`}>
        <Choice label="Stop a release at" options={[...SEVERITIES].reverse().map((s) => [s, capital(s)] as const)} value={policy.failOn} onChange={(value) => set(["scan", "fail_on"], value)} />
      </Row>
    </ul>
  );
}

const total = (list: Score[], field: "hits" | "total") => list.reduce((n, s) => n + s[field], 0);

/** Fires the unseen test set at these rules. */
function Test({ text, engine }: { text: string; engine: Engine }) {
  const [scores, setScores] = useState<Score[] | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const attacks = scores?.filter((s) => s.id !== "benign") ?? [];
  const normal = scores?.filter((s) => s.id === "benign") ?? [];

  async function run() {
    setRunning(true);
    setError("");
    try { setScores(await engine.call<Score[]>("attack", text)); } catch (problem) { setError((problem as Error).message); }
    setRunning(false);
  }

  return (
    <section className="card mt-4 p-5">
      <div className="flex flex-wrap items-center justify-between gap-4"><div><h2 className="text-[14px] font-medium tracking-normal">Test these rules</h2><p className="text-soft">{published.attacks.total} attacks and {published.normal.total} normal messages</p></div><Button icon={Crosshair} onClick={run} disabled={engine.status !== "ready" || running}>{running ? "Testing" : engine.status === "ready" ? "Run the test" : "Starting"}</Button></div>
      {error && <p role="alert" className="mt-3 text-stop">{error}</p>}
      {scores && (
        <div className="mt-4 animate-step border-t border-line pt-4">
          <p className="flex items-center gap-2 text-[16px]"><Check size={16} className="text-pass" /><span><b className="font-semibold">{total(attacks, "hits")} of {total(attacks, "total")}</b> attacks blocked</span></p>
          <p className="mt-1 mb-3 pl-6 text-soft">{total(normal, "hits")} of {total(normal, "total")} normal messages blocked by mistake</p>
          <More title="By type"><dl className="grid gap-1.5">{[...new Set(attacks.map((s) => s.name))].map((name) => { const of = attacks.filter((s) => s.name === name); return <div key={name} className="flex justify-between"><dt className="text-ink">{name}</dt><dd className="tabular-nums">{total(of, "hits")} of {total(of, "total")}</dd></div>; })}</dl></More>
        </div>
      )}
    </section>
  );
}

function Patterns({ values, label, hint, onChange }: { values: string[]; label: string; hint: string; onChange: (values: string[]) => void }) {
  const [draft, setDraft] = useState("");
  function add(event: FormEvent) {
    event.preventDefault();
    const value = draft.trim();
    if (value && !values.includes(value)) onChange([...values.filter((v) => v !== "*"), value]);
    setDraft("");
  }
  return (
    <form className="flex flex-wrap items-center gap-2" onSubmit={add}>
      {values.map((value) => <span key={value} className="inline-flex h-9 items-center gap-1 rounded-[9px] bg-ink/5 pr-1 pl-3"><code>{value}</code><button type="button" className="grid size-7 place-items-center text-soft hover:text-ink" aria-label={`Remove ${value}`} onClick={() => onChange(values.filter((v) => v !== value))}><X size={14} /></button></span>)}
      <input className="field w-40" value={draft} onChange={(e) => setDraft(e.target.value)} placeholder={hint} aria-label={label} /><Button type="submit" icon={Plus} aria-label={label} />
    </form>
  );
}

function NewRule({ onAdd }: { onAdd: (rule: { name: string; phrases: string[]; action: string }) => void }) {
  const [phrase, setPhrase] = useState("");
  function add(event: FormEvent) {
    event.preventDefault();
    const phrases = phrase.split(",").map((p) => p.trim()).filter((p) => /[\p{L}\p{N}]/u.test(p));
    if (!phrases.length) return;
    onAdd({ name: phrases[0], phrases, action: "block" });
    setPhrase("");
  }
  return <form className="mt-2 flex gap-2" onSubmit={add}><input className="field min-w-0 flex-1" value={phrase} onChange={(e) => setPhrase(e.target.value)} placeholder="Phrases in any language, separated by commas" aria-label="Phrases" /><Button type="submit" icon={Plus}>Add</Button></form>;
}

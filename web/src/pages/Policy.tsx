import { Check, Download, ExternalLink, Plus, Trash2, TriangleAlert, Upload, X } from "lucide-react";
import { useRef, useState, type FormEvent, type ReactNode } from "react";
import { change, CHECKS, FRAMEWORKS, KINDS, SEVERITIES, toggle } from "../policy";
import type { Kind, Policy as PolicyValues } from "../types";
import { Button, Choice, save, Switch, Tag } from "../ui";

interface Props {
  text: string;
  policy: PolicyValues | null;
  error: string;
  version: string;
  onChange: (text: string) => void;
}

export default function Policy({ text, policy, error, version, onChange }: Props) {
  const upload = useRef<HTMLInputElement>(null);
  const [view, setView] = useState<"form" | "file">("form");
  return (
    <>
      <div className="mb-8 flex flex-wrap items-center gap-3">
        <Choice label="View" options={[["form", "Settings"], ["file", "YAML"]] as const} value={view} onChange={setView} />
        <span role="status">{error ? <Tag tone="stop" icon={TriangleAlert}>Has a mistake</Tag> : version ? <Tag tone="pass" icon={Check}>Valid, version {version}</Tag> : <Tag tone="idle">Checking</Tag>}</span>
        <div className="flex gap-2 md:ml-auto"><Button icon={Upload} onClick={() => upload.current?.click()}>Upload</Button><Button icon={Download} onClick={() => save("policy.yaml", text)}>Download</Button></div>
        <input ref={upload} type="file" hidden accept=".yaml,.yml" onChange={async (e) => { const file = e.target.files?.[0]; if (file) onChange(await file.text()); e.target.value = ""; }} />
      </div>
      {error && <p role="alert" className="mb-4 text-stop">{error}</p>}
      {view === "form" && policy
        ? <Forms policy={policy} set={(path, value) => onChange(change(text, path, value))} />
        : <textarea className="block h-[560px] w-full resize-y rounded-lg border border-line bg-wash p-4 font-mono text-[12.5px] leading-5 outline-none focus:border-ink" value={text} onChange={(e) => onChange(e.target.value)} spellCheck={false} aria-label="Policy file" />}
    </>
  );
}

const Row = ({ title, note, children }: { title: string; note: string; children: ReactNode }) => (
  <section className="grid gap-x-12 gap-y-4 border-t border-line py-7 first:border-t-0 first:pt-0 lg:grid-cols-[240px_1fr]"><header><h2 className="text-base font-semibold">{title}</h2><p className="text-soft">{note}</p></header><div className="min-w-0">{children}</div></section>
);

function Forms({ policy, set }: { policy: PolicyValues; set: (path: string[], value: unknown) => void }) {
  return (
    <>
      <Row title="Rules to follow" note="Each one switches on the checks it asks for.">
        <ul className="grid gap-3 md:grid-cols-2">{Object.entries(FRAMEWORKS).map(([id, { name, edition, status, source, clauses }]) => (
          <li key={id} className="rounded-lg border border-line p-4">
            <div className="flex items-center justify-between gap-3"><b className="font-semibold">{name}</b><Switch label={name} checked={policy.frameworks.includes(id)} onChange={() => set(["frameworks"], toggle(policy.frameworks, id))} /></div>
            <details><summary className="text-soft underline-offset-4 hover:underline">{Object.keys(clauses).length} checks</summary>
              <p className="mt-2 text-[13px] text-soft">{edition}. {status}. <a className="inline-flex items-center gap-1 text-ink underline" href={source}>Source<ExternalLink size={12} /></a></p>
              <dl className="mt-2 grid gap-2 text-[13px]">{Object.entries(clauses).map(([check, clause]) => <div key={check}><dt className="font-medium">{CHECKS[check]}</dt><dd className="text-soft">{clause}</dd></div>)}</dl></details>
          </li>
        ))}</ul>
      </Row>
      <Row title="Models" note="A star matches anything.">
        <h3 className="mb-2 font-medium">Approved</h3><Patterns values={policy.allow} label="Approve a model" onChange={(values) => set(["models", "allow"], values)} />
        <h3 className="mt-5 mb-2 font-medium">Blocked</h3><Patterns values={policy.deny} label="Block a model" onChange={(values) => set(["models", "deny"], values)} />
      </Row>
      <Row title="Personal data" note="Hidden from the model.">
        <ul className="grid gap-x-10 sm:grid-cols-2">{(Object.keys(KINDS) as Kind[]).map((kind) => (
          <li key={kind} className="flex h-11 items-center justify-between border-b border-line">{KINDS[kind]}<Switch label={KINDS[kind]} checked={policy.mask.includes(kind)} onChange={() => set(["personal_data", "mask"], toggle(policy.mask, kind))} /></li>
        ))}</ul>
      </Row>
      <Row title="Your own words" note="Phrases to block or flag, in any language.">
        <ul className="mb-3">{policy.own.map((rule, index) => (
          <li key={rule.name + index} className="flex min-h-13 items-center gap-3 border-b border-line py-2"><span><span className="block font-medium">{rule.name}</span><span className="block text-[13px] text-soft">{rule.phrases?.join(", ")}</span></span><span className="ml-auto"><Tag tone={rule.action === "flag" ? "warn" : "stop"}>{rule.action === "flag" ? "Flag" : "Block"}</Tag></span><Button look="quiet" icon={Trash2} aria-label={`Delete ${rule.name}`} onClick={() => set(["custom_rules"], policy.own.filter((r) => r !== rule))} /></li>
        ))}</ul>
        <NewRule onAdd={(rule) => set(["custom_rules"], [...policy.own, rule])} />
      </Row>
      <Row title="Strictness" note="When to stop a release or a message.">
        <h3 className="mb-2 font-medium">Stop a release at</h3>
        <Choice label="Stop a release at" options={[...SEVERITIES].reverse().map((s) => [s, s[0].toUpperCase() + s.slice(1)] as const)} value={policy.failOn} onChange={(value) => set(["scan", "fail_on"], value)} />
        <label className="mt-5 block font-medium">Block a message when it's this likely to be an attack<span className="mt-2 flex items-center gap-4"><input className="w-64 accent-ink" type="range" min="0.5" max="0.95" step="0.05" value={policy.threshold} onChange={(e) => set(["attack_threshold"], Number(e.target.value))} /><output>{Math.round(policy.threshold * 100)}%</output></span></label>
      </Row>
    </>
  );
}

function Patterns({ values, label, onChange }: { values: string[]; label: string; onChange: (values: string[]) => void }) {
  const [draft, setDraft] = useState("");
  function add(event: FormEvent) {
    event.preventDefault();
    const value = draft.trim();
    if (value && !values.includes(value)) onChange([...values.filter((v) => v !== "*"), value]);
    setDraft("");
  }
  return (
    <form className="flex flex-wrap items-center gap-2" onSubmit={add}>
      {values.map((value) => <span key={value} className="inline-flex h-9 items-center gap-1 rounded-md bg-wash pr-1 pl-3"><code>{value}</code><button type="button" className="grid size-7 place-items-center text-soft hover:text-ink" aria-label={`Remove ${value}`} onClick={() => onChange(values.filter((v) => v !== value))}><X size={14} /></button></span>)}
      <input className="field w-40" value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="gpt-5*" aria-label={label} /><Button type="submit" icon={Plus} aria-label={label} />
    </form>
  );
}

function NewRule({ onAdd }: { onAdd: (rule: { name: string; phrases: string[]; action: string }) => void }) {
  const [phrase, setPhrase] = useState("");
  const [action, setAction] = useState<"block" | "flag">("block");
  function add(event: FormEvent) {
    event.preventDefault();
    const phrases = phrase.split(",").map((p) => p.trim()).filter((p) => /[\p{L}\p{N}]/u.test(p));
    if (!phrases.length) return;
    onAdd({ name: phrases[0], phrases, action });
    setPhrase("");
  }
  return (
    <form className="flex flex-wrap gap-2" onSubmit={add}>
      <input className="field min-w-0 flex-1 basis-56" value={phrase} onChange={(e) => setPhrase(e.target.value)} placeholder="Phrases, separated by commas" aria-label="Phrases" />
      <Choice label="Action" options={[["block", "Block"], ["flag", "Flag"]] as const} value={action} onChange={setAction} /><Button type="submit" icon={Plus}>Add</Button>
    </form>
  );
}

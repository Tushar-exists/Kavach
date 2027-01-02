import { Check, ChevronDown, Download, Plus, Trash2, Upload, X } from "lucide-react";
import { useRef, useState, type FormEvent, type ReactNode } from "react";
import { short } from "../events";
import { LIVE } from "../live";
import { AGENT_KINDS, change, FRAMEWORKS, KINDS, RISKS, SEVERITIES, toggle } from "../policy";
import type { AgentKind, Kind, Policy as PolicyValues, Project, Risk, ToolAction, ToolRule } from "../types";
import { Button, capital, Choice, PageHead, save, Switch } from "../ui";

interface Props {
  text: string;
  policy: PolicyValues | null;
  error: string;
  saved: boolean;
  project: Project | null;
  onChange: (text: string) => void;
}

export default function Rules({ text, policy, error, saved, project, onChange }: Props) {
  const upload = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState(false);
  return (
    <>
      <PageHead title="Rules" note={LIVE ? "Changes apply to your agents at once." : "These are examples. Change what you like."}>
        <span role="status" className="mr-2 flex empty:hidden items-center gap-1.5 text-soft">{LIVE && !error && (saved ? <><Check size={15} className="text-pass" />Saved</> : "Saving")}</span>
        <Button onClick={() => setFile(!file)}>{file ? "Back to simple" : "Edit as YAML"}</Button>
      </PageHead>
      {error && <p role="alert" className="mb-4 rounded-[10px] bg-stop/8 px-4 py-3 text-[#b81f13]">{LIVE && "Not saved. "}{error}</p>}
      {!file && policy
        ? <Forms policy={policy} project={project} set={(path, value) => onChange(change(text, path, value))} />
        : <>
          <textarea className="block h-[480px] w-full resize-y rounded-[14px] bg-wash p-5 font-mono text-[12.5px] leading-5 outline-none focus:shadow-[inset_0_0_0_2px_var(--color-ink)]" value={text} onChange={(e) => onChange(e.target.value)} spellCheck={false} aria-label="Rules file" />
          <div className="mt-3 flex gap-2"><Button icon={Download} onClick={() => save("policy.yaml", text)}>Download</Button><Button icon={Upload} onClick={() => upload.current?.click()}>Use another file</Button></div>
          <input ref={upload} type="file" hidden accept=".yaml,.yml" onChange={async (e) => { const chosen = e.target.files?.[0]; if (chosen) onChange(await chosen.text()); e.target.value = ""; }} />
        </>}
    </>
  );
}

const Block = ({ title, note, side, children }: { title: string; note: string; side?: ReactNode; children?: ReactNode }) => (
  <section className="border-line px-6 py-5 not-first:border-t"><div className="flex items-center justify-between gap-6"><div><h2 className="text-[15px] leading-6 font-semibold">{title}</h2><p className="text-soft">{note}</p></div>{side}</div>{children && <div className="mt-3">{children}</div>}</section>
);

const Row = ({ title, note, children }: { title: string; note: string; children: ReactNode }) => (
  <details className="group card"><summary className="flex items-center justify-between gap-6 px-6 py-4"><span><span className="block font-medium">{title}</span><span className="block text-soft">{note}</span></span><ChevronDown size={16} className="shrink-0 text-soft transition-[rotate] duration-200 group-open:rotate-180" /></summary><div className="border-t border-line">{children}</div></details>
);

function Kinds<T extends string>({ all, on, onChange }: { all: Record<T, string>; on: T[]; onChange: (next: T[]) => void }) {
  return <ul className="grid gap-x-12 sm:grid-cols-2">{(Object.keys(all) as T[]).map((kind) => <li key={kind} className="flex h-11 items-center justify-between">{all[kind]}<Switch label={all[kind]} checked={on.includes(kind)} onChange={() => onChange(toggle(on, kind))} /></li>)}</ul>;
}

function Forms({ policy, project, set }: { policy: PolicyValues; project: Project | null; set: (path: string[], value: unknown) => void }) {
  const waiting = project?.report.tools.filter((t) => !t.listed && !(t.name in policy.tools)) ?? [];
  const tools: [string, ToolRule][] = [...Object.entries(policy.tools), ...waiting.map((t) => [t.name, { action: "ask" }] as [string, ToolRule])];
  return (
    <div className="grid grid-cols-1 gap-3">
      <div className="card">
        <Block title="Hide from the model" note="The model sees a placeholder. Your files keep the real value."><Kinds all={AGENT_KINDS} on={policy.agentMask} onChange={(next: AgentKind[]) => set(["coding", "mask"], next)} /></Block>
        <Block title="Ask me first" note="The agent waits for your answer before it does any of these.">
          <ul>{(Object.keys(RISKS) as Risk[]).map((risk) => <li key={risk} className="flex min-h-11 items-center justify-between gap-4 py-1.5"><span>{RISKS[risk][0]}<code className="block text-soft">{RISKS[risk][1]}</code></span><Switch label={RISKS[risk][0]} checked={policy.risks.includes(risk)} onChange={() => set(["coding", "ask_before"], toggle(policy.risks, risk))} /></li>)}</ul>
          <h3 className="mt-3 mb-2 text-soft">Your own commands. A star matches anything.</h3><Patterns values={policy.hold} label="Ask before this command" hint="npm publish" onChange={(values) => set(["coding", "hold_commands"], values)} />
        </Block>
        <Block title="Remove planted orders" note="Cuts the paragraph out of a page or file when it tries to give your agent orders." side={<Switch label="Remove planted orders" checked={policy.cut} onChange={() => set(["coding", "planted"], policy.cut ? "ignore" : "remove")} />} />
        <Block title="Stay in the project" note="Asks you before an agent changes a file outside the folder it was started in." side={<Switch label="Stay in the project" checked={policy.outside} onChange={() => set(["coding", "outside"], policy.outside ? "allow" : "ask")} />} />
        <Block title="Keep me sharp" note="Now and then, Kavach asks about a made-up dangerous command. It never runs, and you hear at once that it was practice." side={<Switch label="Keep me sharp" checked={policy.practice} onChange={() => set(["coding", "practice"], !policy.practice)} />} />
        <Block title="Stop at a daily limit" note="For each agent and each app, so a stuck one can't use up your money overnight."><Choice label="Daily limit" options={limits(policy.daily)} value={String(policy.daily ?? 0)} onChange={(value) => set(["spending", "daily_tokens"], Number(value) || null)} /></Block>
      </div>
      <Row title="AI models" note={policy.allow.includes("*") && !policy.deny.length ? "Any model may be used" : `Only ${policy.allow.join(", ")}`}>
        <Block title="Allowed" note="For your agents and in your code. A star matches anything."><Patterns values={policy.allow} label="Allow a model" hint="gpt-5*" onChange={(values) => set(["models", "allow"], values.length ? values : ["*"])} /></Block>
        <Block title="Never allowed" note="Wins over the list above."><Patterns values={policy.deny} label="Block a model" hint="*-preview" onChange={(values) => set(["models", "deny"], values)} /></Block>
      </Row>
      <Row title="Checking a project" note="Which laws to check, and when to stop a release">
        <Block title="Laws and standards" note="Each one switches on the checks it asks for."><ul>{Object.entries(FRAMEWORKS).map(([id, { name, status, source }]) => (
          <li key={id} className="flex items-center justify-between gap-4 py-2"><span><a className="underline-offset-4 hover:underline" href={source}>{name}</a><span className="block text-[13px] leading-[18px] text-soft">{status}</span></span><Switch label={name} checked={policy.frameworks.includes(id)} onChange={() => set(["frameworks"], toggle(policy.frameworks, id))} /></li>
        ))}</ul></Block>
        <Block title="Stop a release at" note="This level or worse."><Choice label="Stop a release at" options={[...SEVERITIES].reverse().map((s) => [s, capital(s)] as const)} value={policy.failOn} onChange={(value) => set(["scan", "fail_on"], value)} /></Block>
      </Row>
      <Row title="An AI product you build" note="For your own app, when you start it with kavach run">
        <Block title="Its tools" note={tools.length ? "A tool that isn't here doesn't run." : "Every tool may run. To limit them, add rules under Edit as YAML."}><ul>{tools.map(([name, rule]) => (
          <li key={name} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 py-2"><span><code className="font-medium">{name}</code>{rule.from_user?.length ? <span className="block text-[13px] text-soft">Only if the user typed "{rule.from_user.join('", "')}"</span> : null}</span>
            <Choice label={`Decision for ${name}`} options={[["allow", "Allow"], ["ask", "Ask"], ["deny", "Deny"]] as const} value={rule.action ?? "allow"} onChange={(action: ToolAction) => set(["tools", "rules", name], { ...rule, action })} /></li>
        ))}</ul></Block>
        <Block title="Customer data to hide" note="The model sees a placeholder. The customer sees the real value."><Kinds all={KINDS} on={policy.mask} onChange={(next: Kind[]) => set(["personal_data", "mask"], next)} /></Block>
        <Block title="Blocked phrases" note="In any language, in questions and answers.">
          <ul>{policy.own.map((rule, index) => (
            <li key={rule.name + index} className="flex items-center gap-3 py-1.5"><span className="min-w-0"><span className="block">{rule.name}</span><span className="block truncate text-[13px] text-soft">{rule.phrases?.join(", ")}</span></span><Button look="quiet" className="ml-auto" icon={Trash2} aria-label={`Delete ${rule.name}`} onClick={() => set(["custom_rules"], policy.own.filter((r) => r !== rule))} /></li>
          ))}</ul>
          <NewRule onAdd={(rule) => set(["custom_rules"], [...policy.own, rule])} />
        </Block>
      </Row>
    </div>
  );
}

/** A few sizes to pick from, and whatever the file says. */
const limits = (now: number | null) => [...new Set([0, 1e6, 5e6, 20e6, now ?? 0])].sort((a, b) => a - b).map((n) => [String(n), n ? `${short(n)} tokens` : "No limit"] as const);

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
  return <form className="mt-2 flex gap-2" onSubmit={add}><input className="field min-w-0 flex-1" value={phrase} onChange={(e) => setPhrase(e.target.value)} placeholder="Phrases, separated by commas" aria-label="Phrases" /><Button type="submit" icon={Plus}>Add</Button></form>;
}

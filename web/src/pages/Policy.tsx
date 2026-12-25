import { Download, ExternalLink, Plus, Trash2, Upload } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";
import { change, CHECKS, FRAMEWORKS, KINDS, SEVERITIES, toggle } from "../policy";
import type { Kind, Policy as PolicyValues } from "../types";
import { save, Section, Switch } from "../ui";

interface Props {
  text: string;
  policy: PolicyValues | null;
  error: string;
  version: string;
  onChange: (text: string) => void;
}

export default function Policy({ text, policy, error, version, onChange }: Props) {
  const upload = useRef<HTMLInputElement>(null);
  return (
    <div className="policy">
      <div className="forms">
        {policy ? <Forms policy={policy} set={(path, value) => onChange(change(text, path, value))} /> : <p className="pad soft">Fix the file on the right to bring the settings back.</p>}
      </div>
      <div className="source">
        <div className="tab">policy.yaml<span>
          <button onClick={() => upload.current?.click()}><Upload size={14} />Upload</button>
          <button onClick={() => save("policy.yaml", text)}><Download size={14} />Download</button>
        </span></div>
        <input ref={upload} type="file" hidden accept=".yaml,.yml" onChange={async (e) => { const file = e.target.files?.[0]; if (file) onChange(await file.text()); e.target.value = ""; }} />
        <textarea value={text} onChange={(e) => onChange(e.target.value)} spellCheck={false} aria-label="Policy file" />
        <p role="status" className={error ? "error" : ""}>{error || (version ? `Valid. Version ${version}` : "Checked once the engine is ready")}</p>
      </div>
    </div>
  );
}

function Forms({ policy, set }: { policy: PolicyValues; set: (path: string[], value: unknown) => void }) {
  return (
    <>
      <Section title="Frameworks" note="Each one switches on the checks it calls for, and is named in every decision.">
        <table>
          <tbody>
            {Object.entries(FRAMEWORKS).map(([id, { name, edition, status, source, clauses }]) => (
              <tr key={id}>
                <td><a href={source}>{name}<ExternalLink size={12} /></a><small>{edition}. {status}.</small>
                  <details><summary>{Object.keys(clauses).length} checks</summary><dl>{Object.entries(clauses).map(([check, clause]) => <div key={check}><dt>{CHECKS[check]}</dt><dd>{clause}</dd></div>)}</dl></details></td>
                <td className="end"><Switch label={name} checked={policy.frameworks.includes(id)} onChange={() => set(["frameworks"], toggle(policy.frameworks, id))} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </Section>
      <Section title="Approved models" note="Names or patterns, such as gpt-5*. Anything else is flagged in code and refused in production.">
        <Patterns values={policy.allow} placeholder="Model or pattern" onChange={(values) => set(["models", "allow"], values)} />
      </Section>
      <Section title="Blocked models" note="Blocked even if a pattern above would allow them.">
        <Patterns values={policy.deny} placeholder="Model or pattern" onChange={(values) => set(["models", "deny"], values)} />
      </Section>
      <Section title="Your own rules" note="Whole phrases, in any language or script.">
        <table>
          <tbody>
            {policy.own.map((rule, index) => (
              <tr key={rule.name + index}>
                <td>{rule.name}<small>{rule.phrases?.join(", ")}</small></td><td className="soft">{rule.action === "flag" ? "Flag" : "Block"}</td>
                <td className="end"><button className="icon" aria-label={`Delete ${rule.name}`} onClick={() => set(["custom_rules"], policy.own.filter((r) => r !== rule))}><Trash2 size={15} /></button></td>
              </tr>
            ))}
          </tbody>
        </table>
        <NewRule onAdd={(rule) => set(["custom_rules"], [...policy.own, rule])} />
      </Section>
      <Section title="Personal data" note="Swapped for placeholders before the model sees it, and put back in the reply.">
        <div className="choices">
          {(Object.keys(KINDS) as Kind[]).map((kind) => (
            <div key={kind}>{KINDS[kind]}<Switch label={KINDS[kind]} checked={policy.mask.includes(kind)} onChange={() => set(["personal_data", "mask"], toggle(policy.mask, kind))} /></div>
          ))}
        </div>
      </Section>
      <Section title="Strictness">
        <div className="choices">
          <label>Stop a release at<select value={policy.failOn} onChange={(e) => set(["scan", "fail_on"], e.target.value)}>{SEVERITIES.map((s) => <option key={s} value={s}>{s[0].toUpperCase() + s.slice(1)}</option>)}</select></label>
          <label>Attack threshold<span><input type="range" min="0.5" max="0.95" step="0.05" value={policy.threshold} onChange={(e) => set(["attack_threshold"], Number(e.target.value))} /><code>{policy.threshold.toFixed(2)}</code></span></label>
        </div>
      </Section>
    </>
  );
}

function Patterns({ values, placeholder, onChange }: { values: string[]; placeholder: string; onChange: (values: string[]) => void }) {
  const [draft, setDraft] = useState("");
  function add(event: FormEvent) {
    event.preventDefault();
    const value = draft.trim();
    if (value && !values.includes(value)) onChange([...values.filter((v) => v !== "*"), value]);
    setDraft("");
  }
  return (
    <form className="chips" onSubmit={add}>
      {values.map((value) => <span key={value}><code>{value}</code><button type="button" aria-label={`Remove ${value}`} onClick={() => onChange(values.filter((v) => v !== value))}>×</button></span>)}
      <input value={draft} onChange={(e) => setDraft(e.target.value)} placeholder={placeholder} aria-label={placeholder} />
      <button><Plus size={14} />Add</button>
    </form>
  );
}

function NewRule({ onAdd }: { onAdd: (rule: { name: string; phrases: string[]; action: string }) => void }) {
  const [phrase, setPhrase] = useState("");
  const [action, setAction] = useState("block");
  function add(event: FormEvent) {
    event.preventDefault();
    const phrases = phrase.split(",").map((p) => p.trim()).filter((p) => /[\p{L}\p{N}]/u.test(p));
    if (!phrases.length) return;
    onAdd({ name: phrases[0], phrases, action });
    setPhrase("");
  }
  return (
    <form className="chips" onSubmit={add}>
      <input value={phrase} onChange={(e) => setPhrase(e.target.value)} placeholder="Phrases, separated by commas" aria-label="Phrases" />
      <select value={action} onChange={(e) => setAction(e.target.value)} aria-label="Action"><option value="block">Block</option><option value="flag">Flag</option></select>
      <button><Plus size={14} />Add rule</button>
    </form>
  );
}

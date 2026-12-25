import { Copy, Download, ExternalLink, Plus, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { CHECKS, FRAMEWORKS, KINDS, MODELS, toYaml } from "../policy";
import type { Framework, Kind, OwnRule, PolicyDraft } from "../types";
import { Card, save, Switch } from "../ui";

const toggle = <T,>(list: T[], item: T) => (list.includes(item) ? list.filter((x) => x !== item) : [...list, item]);

export default function Policy({ draft, onChange }: { draft: PolicyDraft; onChange: (draft: PolicyDraft) => void }) {
  const [phrase, setPhrase] = useState("");
  const [action, setAction] = useState<OwnRule["action"]>("block");
  const [copied, setCopied] = useState(false);
  const yaml = toYaml(draft);
  const set = (change: Partial<PolicyDraft>) => onChange({ ...draft, ...change });

  function add(event: FormEvent) {
    event.preventDefault();
    const clean = phrase.trim();
    if (!/[\p{L}\p{N}]/u.test(clean) || draft.own.some((rule) => rule.phrase === clean)) return;
    set({ own: [...draft.own, { phrase: clean, action }] });
    setPhrase("");
  }

  return (
    <div className="split">
      <div className="stack">
        <Card title="Frameworks" note="Each one switches on the checks it calls for, and is cited in every decision.">
          <table>
            <thead><tr><th>Framework</th><th>Checks</th><th className="wide">Status</th><th /></tr></thead>
            <tbody>
              {(Object.keys(FRAMEWORKS) as Framework[]).map((id) => {
                const { name, edition, status, source, clauses } = FRAMEWORKS[id];
                return (
                  <tr key={id}>
                    <td><a href={source}>{name}<ExternalLink size={12} /></a><small>{edition}</small></td>
                    <td><details><summary>{Object.keys(clauses).length}</summary><ul>{Object.entries(clauses).map(([check, clause]) => <li key={check}><b>{CHECKS[check]}</b>{clause}</li>)}</ul></details></td>
                    <td className="wide soft">{status}</td>
                    <td className="end"><Switch label={name} checked={draft.frameworks.includes(id)} onChange={() => set({ frameworks: toggle(draft.frameworks, id) })} /></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </Card>
        <Card title="Model access" note="A denied model is never called.">
          <table>
            <tbody>
              {MODELS.map(({ id, vendor }) => (
                <tr key={id}>
                  <td><code>{id}</code></td><td className="soft">{vendor}</td>
                  <td className="end"><Switch label={id} checked={!draft.denied.includes(id)} onChange={() => set({ denied: toggle(draft.denied, id) })} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
        <Card title="Custom rules" note="Whole phrases, in any script. Spelling variants are matched for you.">
          <table>
            <tbody>
              {draft.own.map((rule) => (
                <tr key={rule.phrase}>
                  <td>{rule.phrase}</td>
                  <td><span className={`badge ${rule.action}`}>{rule.action === "block" ? "Block" : "Flag"}</span></td>
                  <td className="end"><button className="icon" aria-label={`Delete ${rule.phrase}`} onClick={() => set({ own: draft.own.filter((r) => r !== rule) })}><Trash2 size={15} /></button></td>
                </tr>
              ))}
            </tbody>
          </table>
          <form className="row" onSubmit={add}>
            <input value={phrase} maxLength={80} onChange={(e) => setPhrase(e.target.value)} placeholder="Phrase to match" aria-label="Phrase to match" />
            <select value={action} onChange={(e) => setAction(e.target.value as OwnRule["action"])} aria-label="Action"><option value="block">Block</option><option value="flag">Flag</option></select>
            <button><Plus size={14} />Add rule</button>
          </form>
        </Card>
        <Card title="Personal data" note="Replaced before the model sees it, and restored in the reply.">
          <div className="grid">
            {(Object.keys(KINDS) as Kind[]).map((kind) => (
              <div key={kind}>{KINDS[kind]}<Switch label={KINDS[kind]} checked={draft.mask.includes(kind)} onChange={() => set({ mask: toggle(draft.mask, kind) })} /></div>
            ))}
          </div>
        </Card>
        <Card title="Detection threshold" note="Lower catches more attacks and stops more normal requests. The published results use 0.80.">
          <div className="row">
            <input type="range" min="0.5" max="0.95" step="0.05" value={draft.threshold} aria-label="Detection threshold" onChange={(e) => set({ threshold: Number(e.target.value) })} />
            <output>{draft.threshold.toFixed(2)}</output>
          </div>
        </Card>
      </div>
      <aside>
        <Card title="policy.yaml" action={
          <div className="tools">
            <button className="icon" aria-label="Copy" onClick={async () => { await navigator.clipboard.writeText(yaml); setCopied(true); setTimeout(() => setCopied(false), 1500); }}><Copy size={15} /></button>
            <button className="icon" aria-label="Download" onClick={() => save("policy.yaml", yaml)}><Download size={15} /></button>
          </div>
        }>
          <pre>{yaml}</pre>
          <footer role="status">{copied ? "Copied" : "Changes apply to your next check"}</footer>
        </Card>
      </aside>
    </div>
  );
}

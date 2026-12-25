import { useState, type FormEvent } from "react";
import { FRAMEWORKS, MODELS, toYaml } from "./policy";
import type { OwnRule, PolicyDraft } from "./types";

interface Props {
  draft: PolicyDraft;
  onChange: (draft: PolicyDraft) => void;
}

const toggle = <T,>(list: T[], item: T) => (list.includes(item) ? list.filter((x) => x !== item) : [...list, item]);

function download(draft: PolicyDraft) {
  const url = URL.createObjectURL(new Blob([toYaml(draft)], { type: "text/yaml" }));
  Object.assign(document.createElement("a"), { href: url, download: "policy.yaml" }).click();
  URL.revokeObjectURL(url);
}

export default function PolicyPanel({ draft, onChange }: Props) {
  const [phrase, setPhrase] = useState("");
  const [action, setAction] = useState<OwnRule["action"]>("block");

  function addRule(event: FormEvent) {
    event.preventDefault();
    const clean = phrase.trim();
    if (!/[\p{L}\p{N}]/u.test(clean) || draft.own.some((rule) => rule.phrase === clean)) return;
    onChange({ ...draft, own: [...draft.own, { phrase: clean, action }] });
    setPhrase("");
  }

  return (
    <aside className="panel" aria-label="Your policy">
      <section>
        <h2>Follow</h2>
        <div className="frameworks">
          {FRAMEWORKS.map(({ id, name, about }) => (
            <button key={id} aria-pressed={draft.frameworks.includes(id)}
              onClick={() => onChange({ ...draft, frameworks: toggle(draft.frameworks, id) })}>
              <b>{name}</b>{about}
            </button>
          ))}
        </div>
      </section>
      <section>
        <h2>Models</h2>
        {MODELS.map((model) => (
          <label key={model} className="switch">
            <span>{model}</span>
            <input type="checkbox" role="switch" checked={!draft.denied.includes(model)}
              onChange={() => onChange({ ...draft, denied: toggle(draft.denied, model) })} />
          </label>
        ))}
      </section>
      <section>
        <h2>Your rules</h2>
        <ul>
          {draft.own.map((rule) => (
            <li key={rule.phrase}>
              <i className={rule.action}>{rule.action}</i>
              <span>{rule.phrase}</span>
              <button aria-label={`Remove ${rule.phrase}`}
                onClick={() => onChange({ ...draft, own: draft.own.filter((r) => r !== rule) })}>×</button>
            </li>
          ))}
        </ul>
        <form className="add" onSubmit={addRule}>
          <button type="button" className={action} aria-label={`Action: ${action}. Press to change`}
            onClick={() => setAction(action === "block" ? "flag" : "block")}>{action}</button>
          <input value={phrase} onChange={(e) => setPhrase(e.target.value)} maxLength={80} placeholder="a word or phrase" aria-label="Word or phrase" />
          <button aria-label="Add rule">+</button>
        </form>
      </section>
      <button className="save" onClick={() => download(draft)}>Save policy.yaml</button>
    </aside>
  );
}

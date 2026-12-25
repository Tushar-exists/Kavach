import { CircleCheck, Download, FileCode2, FolderTree, Wrench } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { highlight } from "../highlight";
import { SEVERITIES } from "../policy";
import type { Finding, Project, Severity } from "../types";
import { Empty, Level } from "../ui";

const key = (f: Finding) => `${f.path}:${f.line}:${f.rule}`;

export default function Development({ project, file }: { project: Project; file: string }) {
  const { report, files } = project;
  const [shown, setShown] = useState<Severity | "all">("all");
  const [chosen, setChosen] = useState("");
  const findings = report.findings.filter((f) => shown === "all" || f.severity === shown);
  const current = findings.find((f) => key(f) === chosen) ?? findings.find((f) => f.path === file) ?? findings.find((f) => f.path) ?? findings[0];
  const groups = useMemo(() => {
    const byFile = new Map<string, Finding[]>();
    for (const f of findings) byFile.set(f.path, [...(byFile.get(f.path) ?? []), f]);
    return [...byFile];
  }, [findings]);

  if (!report.findings.length) {
    return <div className="page"><Empty icon={CircleCheck} title="All clear">{`${report.files} files checked`}</Empty><Editor /></div>;
  }
  return (
    <div className="inspector">
      <aside className="list">
        <div className="filters" role="group" aria-label="Severity">
          {(["all", ...SEVERITIES] as const).map((s) => {
            const count = s === "all" ? report.findings.length : report.findings.filter((f) => f.severity === s).length;
            return <button key={s} aria-pressed={shown === s} disabled={!count} onClick={() => setShown(s)}>{s[0].toUpperCase() + s.slice(1)} <span>{count}</span></button>;
          })}
        </div>
        {groups.map(([path, items]) => (
          <section key={path}>
            <h3>{path ? <FileCode2 size={14} /> : <FolderTree size={14} />}<span title={path}>{path || "Whole project"}</span></h3>
            <ul>
              {items.map((f) => (
                <li key={key(f)}>
                  <button aria-current={current && key(f) === key(current)} onClick={() => setChosen(key(f))}>
                    <i className={`dot ${f.severity}`} /><span>{report.rules[f.rule].title}</span>{f.line > 0 && <code>{f.line}</code>}
                  </button>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </aside>
      {current && (
        <>
          <Code path={current.path} text={files[current.path] ?? ""} findings={report.findings.filter((f) => f.path === current.path)} current={current} report={report} onChoose={(f) => setChosen(key(f))} />
          <aside className="detail">
            <Level severity={current.severity} />
            <h2>{report.rules[current.rule].title}</h2>
            <p className="soft">{current.detail}</p>
            <div className="fix"><Wrench size={15} /><p>{report.rules[current.rule].fix}</p></div>
            <details><summary>Why it matters</summary><p>{report.rules[current.rule].why}</p></details>
            {current.clauses.length > 0 && <details><summary>Clauses behind this</summary><ul>{current.clauses.map((c) => <li key={c}>{c}</li>)}</ul></details>}
            <details><summary>It's intended</summary><p>Put this above the line:</p><pre>{`# kavach: accept ${current.rule} reason`}</pre></details>
            <Editor />
          </aside>
        </>
      )}
    </div>
  );
}

function Code({ path, text, findings, current, report, onChoose }: {
  path: string; text: string; findings: Finding[]; current: Finding; report: Project["report"]; onChoose: (f: Finding) => void;
}) {
  const lines = useMemo(() => highlight(path, text), [path, text]);
  const active = useRef<HTMLDivElement>(null);
  useEffect(() => { active.current?.scrollIntoView({ block: "center" }); }, [current]);
  if (!text) return <div className="code"><Empty icon={FolderTree} title="Whole project">{current.detail}</Empty></div>;
  return (
    <div className="code" tabIndex={0} role="region" aria-label={path}>
      <div className="tab"><FileCode2 size={14} />{path}</div>
      <div className="lines">
        {lines.map((html, index) => {
          const here = findings.filter((f) => f.line === index + 1);
          const selected = here.includes(current);
          return (
            <div key={index} ref={selected ? active : undefined} className={`line ${here.length ? `hit ${here[0].severity}` : ""} ${selected ? "selected" : ""}`}>
              <span>{index + 1}</span><code dangerouslySetInnerHTML={{ __html: html || " " }} />
              {here.map((f) => <button key={f.rule} onClick={() => onChoose(f)} aria-pressed={f === current}><i className={`dot ${f.severity}`} />{report.rules[f.rule].title}</button>)}
            </div>
          );
        })}
      </div>
    </div>
  );
}

const Editor = () => (
  <div className="editor">
    <a className="button" href="kavach.vsix" download><Download size={14} />VS Code extension</a>
  </div>
);

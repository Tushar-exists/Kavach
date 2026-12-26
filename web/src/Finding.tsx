import { ArrowDown, ArrowRight, ArrowUp, FileCode2, FolderTree, Wrench } from "lucide-react";
import { useEffect, useMemo } from "react";
import { highlight } from "./highlight";
import type { Finding, Project } from "./types";
import { Button, Drawer, Level, More } from "./ui";

export const key = (f: Finding) => `${f.path}:${f.line}:${f.rule}`;
const AROUND = 7;

interface Props {
  project: Project;
  findings: Finding[];
  chosen: string;
  onChoose: (key: string) => void;
}

/** One row for each kind of problem, however many places it is in. */
export function ProblemTable({ project, findings, onChoose }: Omit<Props, "chosen">) {
  const byRule = new Map<string, Finding[]>();
  for (const f of findings) byRule.set(f.rule, [...(byRule.get(f.rule) ?? []), f]);
  return (
    <table className="table">
      <tbody>{[...byRule].map(([rule, places]) => (
        <tr key={rule} onClick={() => onChoose(key(places[0]))} className="group cursor-pointer hover:bg-wash">
          <td className="w-28 md:pl-3"><Level severity={places[0].severity} /></td>
          <td><button className="text-left font-medium group-hover:underline" aria-haspopup="dialog">{project.report.rules[rule].title}</button></td>
          <td className="text-soft max-md:hidden">{places.length > 1 ? `${new Set(places.map((f) => f.path)).size} files` : <Place finding={places[0]} />}</td>
          <td className="w-20 text-right font-medium md:pr-3!">{places.length}<ArrowRight size={16} className="ml-3 inline text-soft" /></td>
        </tr>
      ))}</tbody>
    </table>
  );
}

export function FindingTable({ project, findings, chosen, onChoose }: Props) {
  return (
    <table className="table">
      <thead className="max-md:hidden"><tr><th className="w-32">Severity</th><th>Finding</th><th>Where</th></tr></thead>
      <tbody>{findings.map((f) => (
        <tr key={key(f)} onClick={() => onChoose(key(f))} aria-selected={key(f) === chosen} className="group cursor-pointer aria-selected:bg-wash hover:bg-wash">
          <td className="w-28 md:pl-3"><Level severity={f.severity} /></td>
          <td><button className="text-left font-medium group-hover:underline" aria-haspopup="dialog">{project.report.rules[f.rule].title}</button><span className="block text-[13px] leading-[18px] text-soft">{f.detail}</span><span className="block truncate text-soft md:hidden"><Place finding={f} /></span></td>
          <td className="text-soft max-md:hidden"><Place finding={f} /></td>
        </tr>
      ))}</tbody>
    </table>
  );
}

const Place = ({ finding: { path, line } }: { finding: Finding }) =>
  path ? <code title={path}>{path.split("/").at(-1)}{line > 0 && `:${line}`}</code> : <>Whole project</>;

export function FindingDrawer({ project, findings, chosen, onChoose }: Props) {
  const at = findings.findIndex((f) => key(f) === chosen);
  useEffect(() => {
    const move = (event: KeyboardEvent) => {
      const step = { ArrowDown: 1, ArrowUp: -1 }[event.key];
      const next = step && findings[at + step];
      if (!next || at < 0) return;
      event.preventDefault();
      onChoose(key(next));
    };
    addEventListener("keydown", move);
    return () => removeEventListener("keydown", move);
  }, [at, findings, onChoose]);

  const f = findings[at];
  if (!f) return null;
  const rule = project.report.rules[f.rule];
  return (
    <Drawer title={`${at + 1} of ${findings.length}`} onClose={() => onChoose("")}>
      <div className="mb-3 flex items-center justify-between"><Level severity={f.severity} /><span className="flex gap-1">
        <Button look="quiet" icon={ArrowUp} aria-label="Previous finding" disabled={!at} onClick={() => onChoose(key(findings[at - 1]))} />
        <Button look="quiet" icon={ArrowDown} aria-label="Next finding" disabled={at === findings.length - 1} onClick={() => onChoose(key(findings[at + 1]))} /></span></div>
      <h2 className="text-2xl leading-8 font-semibold">{rule.title}</h2>
      <p className="mt-1 mb-5 text-soft">{f.detail}</p>
      <Code finding={f} text={project.files[f.path] ?? ""} />
      <div className="my-5 flex gap-3 rounded-lg bg-wash p-4"><Wrench size={18} className="mt-0.5 shrink-0" /><p>{rule.fix}</p></div>
      <More title="Why it matters">{rule.why}</More>
      {f.clauses.length > 0 && <More title="Rules behind it"><ul className="grid gap-1">{f.clauses.map((c) => <li key={c}>{c}</li>)}</ul></More>}
      <More title="It's intended">Put this above the line, with your reason:<pre className="mt-2 overflow-x-auto rounded bg-wash p-3 text-ink">{`# kavach: accept ${f.rule} reason`}</pre></More>
    </Drawer>
  );
}

function Code({ finding: { path, line }, text }: { finding: Finding; text: string }) {
  const lines = useMemo(() => highlight(path, text), [path, text]);
  if (!text || !line) return <p className="flex items-center gap-2 text-soft"><FolderTree size={16} />{path || "This is about the whole project, not one line."}</p>;
  const from = Math.max(0, line - 1 - AROUND);
  return (
    <figure className="overflow-hidden rounded-lg border border-line">
      <figcaption className="flex items-center gap-2 border-b border-line px-3 py-2 text-soft" title={path}><FileCode2 size={15} /><code className="truncate">{path}</code></figcaption>
      <pre className="overflow-x-auto py-2">{lines.slice(from, line + AROUND).map((html, i) => {
        const here = from + i + 1 === line;
        return <div key={i} className={`flex min-w-max pr-4 ${here ? "bg-stop/8 shadow-[inset_3px_0_0_var(--color-stop)]" : ""}`}><span className="w-12 shrink-0 pr-4 text-right text-soft select-none">{from + i + 1}</span><code dangerouslySetInnerHTML={{ __html: html || " " }} /></div>;
      })}</pre>
    </figure>
  );
}

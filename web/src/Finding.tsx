import { ArrowDown, ArrowUp, ChevronRight, FileCode2, FolderTree, Wrench } from "lucide-react";
import { AnimatePresence } from "motion/react";
import { useEffect, useMemo } from "react";
import { highlight } from "./highlight";
import { SEVERITIES } from "./policy";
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

/** One group for each kind of problem, the worst first. */
export function grouped(findings: Finding[]): [string, Finding[]][] {
  const byRule = new Map<string, Finding[]>();
  for (const f of findings) byRule.set(f.rule, [...(byRule.get(f.rule) ?? []), f]);
  return [...byRule].sort(([, [a]], [, [b]]) => SEVERITIES.indexOf(a.severity) - SEVERITIES.indexOf(b.severity));
}

/** One row for each kind of problem, however many places it is in. */
export const ProblemList = ({ project, findings, onChoose }: Omit<Props, "chosen">) => (
  <ul className="card overflow-hidden">{grouped(findings).map(([rule, places]) => {
    const { title } = project.report.rules[rule];
    const files = new Set(places.map((f) => f.path)).size;
    return (
      <li key={rule} className="border-line not-first:border-t">
        <button aria-haspopup="dialog" onClick={() => onChoose(key(places[0]))} className="group grid w-full grid-cols-[1fr_auto] items-center gap-x-6 gap-y-1 px-5 py-3.5 text-left transition-colors duration-100 hover:bg-wash focus-visible:-outline-offset-2 md:grid-cols-[84px_1fr_auto_16px]">
          <Level severity={places[0].severity} />
          <span className="min-w-0 max-md:order-last max-md:col-span-2"><span className="block font-medium">{title}</span></span>
          <span className="text-right text-soft">{!places[0].path ? "Whole project" : places.length === 1 ? <Place finding={places[0]} /> : `${places.length} places in ${files} ${files === 1 ? "file" : "files"}`}</span>
          <ChevronRight size={16} className="text-soft transition-[translate] duration-200 group-hover:translate-x-0.5 max-md:hidden" />
        </button>
      </li>
    );
  })}</ul>
);

const Place = ({ finding: { path, line } }: { finding: Finding }) =>
  path ? <code title={path}>{path.split("/").at(-1)}{line > 0 && `:${line}`}</code> : <>Whole project</>;

export function FindingDetail({ project, findings, chosen, onChoose }: Props) {
  const at = findings.findIndex((f) => key(f) === chosen);
  useEffect(() => {
    const move = (event: KeyboardEvent) => {
      if ((event.target as HTMLElement).closest?.("input, textarea, select, dialog")) return;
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
    <>
      <div className="mb-3 flex items-center justify-between"><Level severity={f.severity} /><span className="flex items-center gap-1 text-soft">
        <span className="mr-1 text-[13px] tabular-nums">{at + 1} of {findings.length}</span>
        <Button look="quiet" icon={ArrowUp} aria-label="Previous finding" disabled={!at} onClick={() => onChoose(key(findings[at - 1]))} />
        <Button look="quiet" icon={ArrowDown} aria-label="Next finding" disabled={at === findings.length - 1} onClick={() => onChoose(key(findings[at + 1]))} /></span></div>
      <div key={chosen} className="animate-step">
      <h2 className="text-[22px] leading-7 font-semibold">{rule.title}</h2>
      <p className="mt-1 mb-5 text-soft">{f.detail}</p>
      <Code finding={f} text={project.files[f.path] ?? ""} />
      <div className="my-5 flex gap-3 rounded-xl bg-wash p-4"><Wrench size={17} className="mt-0.5 shrink-0" /><div><h3 className="font-medium">How to fix it</h3><p className="text-soft">{rule.fix}</p></div></div>
      <More title="Why it matters">{rule.why}</More>
      {f.clauses.length > 0 && <More title="Rules behind it"><ul className="grid gap-1">{f.clauses.map((c) => <li key={c}>{c}</li>)}</ul></More>}
      <More title="It's intended">Put this above the line, with your reason:<pre className="mt-2 overflow-x-auto rounded-lg bg-wash p-3 text-ink">{`# kavach: accept ${f.rule} reason`}</pre></More>
      </div>
    </>
  );
}

export const FindingDrawer = (props: Props) => (
  <AnimatePresence>{props.findings.some((f) => key(f) === props.chosen) && <Drawer key="finding" title={props.project.name} onClose={() => props.onChoose("")}><FindingDetail {...props} /></Drawer>}</AnimatePresence>
);

function Code({ finding: { path, line }, text }: { finding: Finding; text: string }) {
  const lines = useMemo(() => highlight(path, text), [path, text]);
  if (!text || !line) return <p className="flex items-center gap-2 text-soft"><FolderTree size={16} />{path || "This is about the whole project, not one line."}</p>;
  const from = Math.max(0, line - 1 - AROUND);
  return (
    <figure className="overflow-hidden rounded-xl shadow-control">
      <figcaption className="flex items-center gap-2 border-b border-line bg-wash px-3 py-2 text-soft" title={path}><FileCode2 size={15} className="shrink-0" /><code className="truncate">{path}</code></figcaption>
      <pre className="overflow-x-auto py-2">{lines.slice(from, line + AROUND).map((html, i) => {
        const here = from + i + 1 === line;
        return <div key={i} className={`flex min-w-max pr-4 ${here ? "bg-stop/8 shadow-[inset_3px_0_0_var(--color-stop)]" : ""}`}><span className="w-12 shrink-0 pr-4 text-right text-soft select-none">{from + i + 1}</span><code dangerouslySetInnerHTML={{ __html: html || " " }} /></div>;
      })}</pre>
    </figure>
  );
}

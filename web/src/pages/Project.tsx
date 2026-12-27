import { Check, Download, FileText, FolderOpen, GitBranch } from "lucide-react";
import { useState, type FormEvent } from "react";
import { checksOf } from "../checks";
import { last } from "../events";
import { FindingDrawer, grouped, ProblemList } from "../Finding";
import { CHECKS } from "../policy";
import type { Project as Opened } from "../types";
import { Button, Choice, Empty, look, PageHead, save, SITE } from "../ui";
import { useGovernance } from "../record";
import Inventory from "./Inventory";
import { RunningApp, SignOff } from "./Release";

const WORKFLOW = `name: AI governance
on: pull_request
permissions:
  contents: read
  security-events: write
jobs:
  kavach:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - id: kavach
        uses: Tushar-exists/Kavach@main
      - if: always()
        uses: github/codeql-action/upload-sarif@v3
        with:
          sarif_file: \${{ steps.kavach.outputs.sarif }}`;

type View = "problems" | "app" | "sign" | "more";
interface Props {
  project: Opened;
  sample: boolean;
  blocking: number;
  policy: string;
  chosen: string;
  onChoose: (key: string) => void;
  onScan: () => void;
  onApprove?: (model: string) => void;
}

export default function Project({ project, sample, blocking, policy, chosen, onChoose, onScan, onApprove }: Props) {
  const [view, setView] = useState<View>("problems");
  const { report, name } = project;
  const { record, send } = useGovernance(project.path);
  const findings = grouped(report.findings).flatMap(([, places]) => places);
  const toFix = findings.filter((f) => f.severity !== "low");
  const smaller = findings.filter((f) => f.severity === "low");
  const passing = checksOf(report).filter((c) => !c.found);
  const file = name.split("/").at(-1);
  return (
    <>
      <PageHead title={name} note={<>{sample && "Example project. "}{blocking ? <span className="text-stop">{blocking} to fix before release</span> : <span className="text-pass">Ready to release</span>}</>}>
        <Button icon={FileText} onClick={() => save(`${file}-ai-governance.html`, record?.html ?? report.html)}>Report</Button>
        <Button look="main" onClick={onScan}>{sample ? "Check my project" : "Check another"}</Button>
      </PageHead>
      <div className="mb-5"><Choice label="View" options={[["problems", "Code"], ["app", "Running app"], ["sign", "Sign-off"], ["more", "More"]] as const} value={view} onChange={setView} /></div>

      {view === "problems" && <>
        <div>{toFix.length ? <ProblemList project={project} findings={toFix} onChoose={onChoose} /> : <Empty icon={Check} title="Nothing to fix">{report.files} files checked</Empty>}</div>
        {smaller.length > 0 && <details className="mt-4 px-1"><summary className="w-fit text-soft hover:text-ink">{smaller.length} smaller {smaller.length === 1 ? "point" : "points"} worth a look</summary><div className="pt-3"><ProblemList project={project} findings={smaller} onChoose={onChoose} /></div></details>}
        {passing.length > 0 && <details className="mt-4 px-1"><summary className="flex w-fit items-center gap-2 text-soft hover:text-ink"><Check size={15} className="text-pass" />{passing.length} checks pass</summary><p className="pt-2 pl-6 text-soft">{passing.map((c) => CHECKS[c.check]).join(", ")}</p></details>}
      </>}
      {view === "app" && <RunningApp key={project.path ?? ""} record={record} send={send} />}
      {view === "sign" && <SignOff record={record} send={send} />}
      {view === "more" && <>
        <Inventory project={project} onApprove={onApprove} />
        <h2 className="mt-10 mb-3 text-[15px] font-semibold">Automate</h2>
        <ul className="card">
          <Get title="On every pull request" text="A GitHub Action that stops a release when a rule breaks."><Button icon={GitBranch} onClick={() => save("kavach.yml", WORKFLOW)}>kavach.yml</Button></Get>
          <Get title="Your rules" text="Keep this file in your project."><Button icon={Download} onClick={() => save("policy.yaml", policy)}>policy.yaml</Button></Get>
          <Get title="In VS Code" text="See problems when you save."><a className={look()} href={`${SITE}/kavach.vsix`} download><Download size={16} />Extension</a></Get>
          <Get title="For other tools" text="The findings in the standard SARIF format."><Button icon={Download} onClick={() => save(`${file}.sarif`, report.sarif)}>SARIF</Button></Get>
        </ul>
      </>}
      <FindingDrawer project={project} findings={findings} chosen={chosen} onChoose={onChoose} />
    </>
  );
}

/** The app's first step: the folders your agents work in are already known. */
export function Pick({ folders, onFolder, onGitHub }: { folders: string[]; onFolder: (path: string) => Promise<void>; onGitHub: () => void }) {
  const [path, setPath] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  async function open(folder: string) {
    if (!folder.trim()) return;
    setBusy(folder);
    setError("");
    try { await onFolder(folder); } catch (problem) { setError((problem as Error).message); }
    setBusy("");
  }
  const known = [...new Set(folders.filter(Boolean))];
  return (
    <>
      <PageHead title="Project" note="Finds exposed keys, unapproved models and risky AI code, with the line and the fix." />
      {known.length > 0 && <ul className="card mb-6">{known.map((folder) => <li key={folder} className="flex items-center gap-4 border-line px-5 py-3.5 not-first:border-t"><span className="min-w-0"><b className="block font-medium">{last(folder)}</b><span className="block truncate text-[13px] text-soft">{folder}</span></span><Button className="ml-auto" disabled={!!busy} onClick={() => open(folder)}>{busy === folder ? "Checking" : "Check"}</Button></li>)}</ul>}
      <form className="flex flex-wrap gap-2" onSubmit={(e: FormEvent) => { e.preventDefault(); open(path); }}>
        <input className="field min-w-0 grow basis-64" value={path} onChange={(e) => setPath(e.target.value)} placeholder="Full path of a folder" aria-label="Full path of a folder" spellCheck={false} />
        <Button type="submit" look="main" icon={FolderOpen} disabled={!!busy}>{busy && busy === path ? "Checking" : "Check folder"}</Button><Button icon={GitBranch} onClick={onGitHub}>From GitHub</Button>
      </form>
      {error && <p role="alert" className="mt-3 text-stop">{error}</p>}
    </>
  );
}

const Get = ({ title, text, children }: { title: string; text: string; children: React.ReactNode }) => (
  <li className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 border-line px-5 py-4 not-first:border-t"><span><span className="block font-medium">{title}</span><span className="block text-soft">{text}</span></span>{children}</li>
);

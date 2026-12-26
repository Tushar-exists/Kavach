import { Check, Download, FileText, GitBranch } from "lucide-react";
import { useState } from "react";
import { checksOf } from "../checks";
import { FindingDrawer, grouped, ProblemList } from "../Finding";
import { CHECKS } from "../policy";
import type { Project as Opened } from "../types";
import { Button, Choice, Empty, look, PageHead, save } from "../ui";
import Inventory from "./Inventory";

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

type View = "problems" | "ai" | "automate";
interface Props {
  project: Opened;
  sample: boolean;
  blocking: number;
  policy: string;
  chosen: string;
  onChoose: (key: string) => void;
  onScan: () => void;
  onApprove: (model: string) => void;
}

export default function Project({ project, sample, blocking, policy, chosen, onChoose, onScan, onApprove }: Props) {
  const [view, setView] = useState<View>("problems");
  const { report, name } = project;
  const findings = grouped(report.findings).flatMap(([, places]) => places);
  const passing = checksOf(report).filter((c) => !c.found);
  const file = name.split("/").at(-1);
  return (
    <>
      <PageHead title={name} note={<>{sample && "Example project. "}{blocking ? <span className="text-stop">{blocking} to fix before release</span> : <span className="text-pass">Ready to release</span>}</>}>
        <Button icon={FileText} onClick={() => save(`${file}-ai-governance.html`, report.html)}>Report</Button>
        <Button look="main" onClick={onScan}>{sample ? "Scan my project" : "Scan another"}</Button>
      </PageHead>
      <div className="mb-5"><Choice label="View" options={[["problems", "Problems"], ["ai", "AI used"], ["automate", "Automate"]] as const} value={view} onChange={setView} /></div>

      {view === "problems" && <>
        <div data-tour="problems">{findings.length ? <ProblemList project={project} findings={findings} onChoose={onChoose} /> : <Empty icon={Check} title="Nothing to fix">{report.files} files checked</Empty>}</div>
        {passing.length > 0 && <details className="mt-4 px-1"><summary className="flex w-fit items-center gap-2 text-soft hover:text-ink"><Check size={15} className="text-pass" />{passing.length} checks pass</summary><p className="pt-2 pl-6 text-soft">{passing.map((c) => CHECKS[c.check]).join(", ")}</p></details>}
      </>}
      {view === "ai" && <Inventory project={project} onApprove={onApprove} />}
      {view === "automate" && (
        <ul className="card">
          <Get title="On every pull request" text="A GitHub Action that stops a release when a rule breaks."><Button icon={GitBranch} onClick={() => save("kavach.yml", WORKFLOW)}>kavach.yml</Button></Get>
          <Get title="Your rules" text="Keep this file in your project."><Button icon={Download} onClick={() => save("policy.yaml", policy)}>policy.yaml</Button></Get>
          <Get title="In VS Code" text="See problems when you save."><a className={look()} href="kavach.vsix" download><Download size={16} />Extension</a></Get>
          <Get title="For other tools" text="The findings in the standard SARIF format."><Button icon={Download} onClick={() => save(`${file}.sarif`, report.sarif)}>SARIF</Button></Get>
        </ul>
      )}
      <FindingDrawer project={project} findings={findings} chosen={chosen} onChoose={onChoose} />
    </>
  );
}

const Get = ({ title, text, children }: { title: string; text: string; children: React.ReactNode }) => (
  <li className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 border-line px-5 py-4 not-first:border-t"><span><span className="block font-medium">{title}</span><span className="block text-soft">{text}</span></span>{children}</li>
);

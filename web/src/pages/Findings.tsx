import { Check, Download } from "lucide-react";
import { useState } from "react";
import { FindingDrawer, FindingTable } from "../Finding";
import { SEVERITIES } from "../policy";
import type { Project, Severity } from "../types";
import { Choice, Empty, look } from "../ui";

export default function Findings({ project, chosen, onChoose }: { project: Project; chosen: string; onChoose: (key: string) => void }) {
  const [shown, setShown] = useState<Severity | "all">("all");
  const { findings, files } = project.report;
  const count = (severity: Severity) => findings.filter((f) => f.severity === severity).length;
  const list = [...findings].sort((a, b) => SEVERITIES.indexOf(a.severity) - SEVERITIES.indexOf(b.severity)).filter((f) => shown === "all" || f.severity === shown);
  const options = [["all", `All ${findings.length}`] as const, ...SEVERITIES.filter(count).map((s) => [s, `${s[0].toUpperCase()}${s.slice(1)} ${count(s)}`] as const)];
  return (
    <>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <Choice label="Severity" options={options} value={shown} onChange={setShown} />
        <a className={look()} href="kavach.vsix" download><Download size={16} />VS Code extension</a>
      </div>
      {list.length ? <FindingTable project={project} findings={list} chosen={chosen} onChoose={onChoose} /> : <Empty icon={Check} title="Nothing to fix">{files} files checked</Empty>}
      {chosen && <FindingDrawer project={project} findings={list} chosen={chosen} onChoose={onChoose} />}
    </>
  );
}

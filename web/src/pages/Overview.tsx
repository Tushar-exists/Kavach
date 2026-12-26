import { ArrowRight, Bot, Check, CodeXml, DoorClosed, DoorOpen, RotateCcw, type LucideIcon } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Call } from "../Call";
import { FindingDrawer, ProblemTable } from "../Finding";
import held from "../held.json";
import { SEVERITIES } from "../policy";
import scenes from "../scenes.json";
import type { Judged, Project } from "../types";
import { Button, Empty, look, Mark, Section } from "../ui";

interface Props {
  project: Project;
  blocking: number;
  chosen: string;
  onChoose: (key: string) => void;
}

export default function Overview({ project, blocking, chosen, onChoose }: Props) {
  const [replay, setReplay] = useState(0);
  const { findings, files } = project.report;
  const worst = [...findings].sort((a, b) => SEVERITIES.indexOf(a.severity) - SEVERITIES.indexOf(b.severity));
  return (
    <>
      <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
        <h2 className="text-[28px] leading-9 font-semibold tracking-[-0.01em]">{blocking ? <>{blocking} to fix before {project.name} can ship</> : <>{project.name} can ship</>}</h2>
        {findings.length > 0 && <a className={look("main")} href="#development">Start fixing<ArrowRight size={16} /></a>}
      </div>

      <ol className="mb-12 grid md:grid-cols-[168px_168px_1fr]">
        <Stop icon={CodeXml} name="Code" href="#development" line="bg-[#b9c5c7]"><b className="block text-[32px] leading-10 font-semibold">{findings.length}</b><span className="text-soft">{findings.length ? "findings" : "findings, all clear"}<br />in {files} files</span></Stop>
        <Stop icon={blocking ? DoorClosed : DoorOpen} name="Release" href="#release" line="bg-safe" tone={blocking ? "bg-stop text-white" : "bg-pass text-white"}><b className={`block text-[32px] leading-10 font-semibold ${blocking ? "text-stop" : "text-pass"}`}>{blocking ? "Blocked" : "Clear"}</b><span className="text-soft">{blocking ? `by ${blocking} of them` : "to release"}</span></Stop>
        <Stop icon={Bot} name="Live" href="#tools" tone="bg-safe text-white">
          <Call key={replay} scene={scenes[0]} judged={held as Judged} />
          <p className="mt-3 flex flex-wrap items-center justify-between gap-2"><span className="flex items-center gap-2 text-soft"><Mark className="size-4" />An example attack, stopped by Kavach's own code</span>
            <span className="flex gap-1"><Button look="quiet" icon={RotateCcw} onClick={() => setReplay(replay + 1)}>Replay</Button><a className={look()} href="#tools">Try your own</a></span></p>
        </Stop>
      </ol>

      <Section title="Fix these first" action={findings.length > 0 && <a className={look("quiet")} href="#development">See all {findings.length}<ArrowRight size={16} /></a>}>
        {findings.length ? <ProblemTable project={project} findings={worst} onChoose={onChoose} /> : <Empty icon={Check} title="Nothing to fix">{files} files checked</Empty>}
      </Section>
      {chosen && <FindingDrawer project={project} findings={worst} chosen={chosen} onChoose={onChoose} />}
    </>
  );
}

/** One stop on the line from code to live. The line runs across on a desk and down on a phone. */
const Stop = ({ icon: Icon, name, href, tone = "bg-ink text-white", line, children }: { icon: LucideIcon; name: string; href: string; tone?: string; line?: string; children: ReactNode }) => (
  <li className="relative pb-6 pl-14 md:pb-0 md:pl-0">
    {line && <i className={`absolute top-9 bottom-0 left-[17px] w-0.5 md:top-[17px] md:right-0 md:bottom-auto md:left-9 md:h-0.5 md:w-auto ${line}`} />}
    <a href={href} className="group mb-3 flex items-center gap-3 font-semibold md:mb-4"><span className={`relative grid size-9 place-items-center rounded-full max-md:absolute max-md:left-0 ${tone}`}><Icon size={18} /></span><span className="relative bg-white pr-3 group-hover:underline max-md:leading-9">{name}</span></a>
    {children}
  </li>
);

import { BadgeCheck, Boxes, Check, Crosshair, DoorClosed, DoorOpen, Download, FileText, FlaskConical, Gauge, GitBranch, IdCard, KeyRound, ScrollText, ShieldAlert, Syringe, Terminal, Waypoints, Wrench, X, type LucideIcon } from "lucide-react";
import { useState } from "react";
import { CHECKS } from "../policy";
import type { Project, Score } from "../types";
import { Button, look, More, save, Section, Tag } from "../ui";
import type { Engine } from "../useEngine";
import Detection from "./Detection";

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

const ICONS: Record<string, LucideIcon> = {
  model: BadgeCheck, secret: KeyRound, gateway: Waypoints, limits: Gauge, output_execution: Terminal, tools: Wrench,
  injection: Syringe, model_supply: Boxes, logging: ScrollText, personal_data: IdCard, evaluation: FlaskConical,
};
const LEVELS = ["low", "medium", "high", "critical"];

export default function Gate({ project, policy, blocking, engine }: { project: Project; policy: string; blocking: number; engine: Engine }) {
  const { report } = project;
  const [scores, setScores] = useState<Score[] | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const stops = (severity: string) => LEVELS.indexOf(severity) >= LEVELS.indexOf(report.fail_on);
  const checks = [...new Set(Object.values(report.rules).map((rule) => rule.check))].map((check) => {
    const found = report.findings.filter((f) => report.rules[f.rule].check === check);
    return { check, found: found.length, blocks: found.filter((f) => stops(f.severity)).length };
  }).sort((a, b) => b.blocks - a.blocks || b.found - a.found);
  const file = project.name.split("/").at(-1);

  async function attack() {
    setRunning(true);
    setError("");
    try {
      setScores(await engine.call<Score[]>("attack", policy));
    } catch (problem) {
      setError((problem as Error).message);
    }
    setRunning(false);
  }

  return (
    <>
      <div className="mb-8 flex flex-wrap items-center gap-4">
        <span className={`grid size-12 place-items-center rounded-full text-white ${blocking ? "bg-stop" : "bg-pass"}`}>{blocking ? <DoorClosed size={24} /> : <DoorOpen size={24} />}</span>
        <h2 className="text-[28px] leading-9 font-semibold tracking-[-0.01em]">{blocking ? "Release blocked" : "Clear to release"}</h2>
        <div className="flex gap-2 md:ml-auto"><Button icon={FileText} onClick={() => save(`${file}-ai-governance.html`, report.html)}>Report</Button><Button icon={Download} onClick={() => save(`${file}.sarif`, report.sarif)}>SARIF</Button></div>
      </div>
      <ul className="grid gap-x-12 md:grid-cols-2">
        {checks.map(({ check, found, blocks }) => {
          const Icon = ICONS[check] ?? ShieldAlert;
          return (
            <li key={check} className="flex h-13 items-center gap-3 border-t border-line"><Icon size={18} className="text-soft" /><span className="font-medium">{CHECKS[check]}</span>
              <span className="ml-auto">{blocks ? <a href="#development" className="hover:underline"><Tag tone="stop" icon={X}>{blocks} to fix</Tag></a> : found ? <a href="#development" className="hover:underline"><Tag tone="warn">{found} to review</Tag></a> : <Tag tone="pass" icon={Check}>Pass</Tag>}</span></li>
          );
        })}
      </ul>
      <Section title="Attack test" note="420 prompts it had never seen, in three languages." action={<Button look="main" icon={Crosshair} onClick={attack} disabled={engine.status !== "ready" || running}>{running ? "Attacking" : "Attack my policy"}</Button>}>
        {error && <p role="alert" className="mb-3 text-stop">{error}</p>}
        <Detection scores={scores} />
      </Section>
      <Section title="On every pull request" action={<Button icon={GitBranch} onClick={() => save("kavach.yml", WORKFLOW)}>Get the GitHub Action</Button>}>
        <More title="See the file"><pre className="overflow-x-auto rounded-lg bg-wash p-4 text-ink">{WORKFLOW}</pre></More>
      </Section>
      {!report.findings.length && <a className={`${look()} mt-6`} href="#overview">Back to the overview</a>}
    </>
  );
}

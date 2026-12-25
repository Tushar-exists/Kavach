import { BadgeCheck, Boxes, Check, Crosshair, DoorClosedLocked, DoorOpen, Download, FileText, FlaskConical, Gauge, IdCard, KeyRound, ScrollText, ShieldAlert, Syringe, Terminal, Waypoints, type LucideIcon } from "lucide-react";
import { useState } from "react";
import { CHECKS } from "../policy";
import type { Project, Score } from "../types";
import { save, Section } from "../ui";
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
  model: BadgeCheck, secret: KeyRound, gateway: Waypoints, limits: Gauge, output_execution: Terminal,
  injection: Syringe, model_supply: Boxes, logging: ScrollText, personal_data: IdCard, evaluation: FlaskConical,
};

interface Props {
  project: Project;
  policy: string;
  blocking: number;
  engine: Engine;
  onFile: (path: string) => void;
}

export default function Release({ project, policy, blocking, engine, onFile }: Props) {
  const { report } = project;
  const [scores, setScores] = useState<Score[] | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const levels = ["low", "medium", "high", "critical"];
  const stops = (severity: string) => levels.indexOf(severity) >= levels.indexOf(report.fail_on);
  const areas = [...new Set(Object.values(report.rules).map((rule) => rule.check))].map((check) => {
    const found = report.findings.filter((f) => report.rules[f.rule].check === check);
    return { check, found, blocks: found.filter((f) => stops(f.severity)).length };
  }).sort((a, b) => b.blocks - a.blocks || b.found.length - a.found.length);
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
    <div className="page">
      <div className="verdict">
        <h2 className={blocking ? "shut" : "clear"}>{blocking ? <DoorClosedLocked size={28} /> : <DoorOpen size={28} />}{blocking ? "Release blocked" : "Clear to release"}</h2>
        <div className="actions">
          <button className="primary" onClick={() => save(`${file}-ai-governance.html`, report.html)}><FileText size={15} />Report</button>
          <button onClick={() => save(`${file}.sarif`, report.sarif)}><Download size={15} />SARIF</button>
        </div>
      </div>
      <ul className="gate">
        {areas.map(({ check, found, blocks }) => {
          const Icon = ICONS[check] ?? ShieldAlert;
          return (
            <li key={check} className={blocks ? "stop" : found.length ? "note" : "pass"}>
              <a href={found.length ? "#development" : undefined} title={[...new Set(found.map((f) => f.detail))].join("\n")} onClick={() => found[0] && onFile(found[0].path)}>
                <Icon size={18} /><b>{CHECKS[check]}</b><strong>{found.length || <Check size={18} aria-label="Passes" />}</strong>
              </a>
            </li>
          );
        })}
      </ul>
      <Section title="Attack test" action={<button onClick={attack} disabled={engine.status !== "ready" || running}><Crosshair size={15} />{running ? "Attacking" : "Run on my policy"}</button>}>
        {error && <p className="error pad">{error}</p>}
        <Detection scores={scores} />
      </Section>
      <details className="setup"><summary>Add this gate to GitHub</summary>
        <button onClick={() => save("kavach.yml", WORKFLOW)}><Download size={15} />.github/workflows/kavach.yml</button>
        <pre className="pad">{WORKFLOW}</pre>
      </details>
    </div>
  );
}

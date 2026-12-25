import { Check, Crosshair, Download, FileText, X } from "lucide-react";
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

interface Props {
  project: Project;
  policy: string;
  blocking: number;
  engine: Engine;
}

export default function Release({ project, policy, blocking, engine }: Props) {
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
        <h2>{blocking ? `The gate is closed: ${blocking} to fix` : "The gate is open"}</h2>
        <p>{report.files} files checked. A finding at <b>{report.fail_on}</b> or above stops the release.</p>
        <div className="actions">
          <button className="primary" onClick={() => save(`${file}-ai-governance.html`, report.html)}><FileText size={15} />Download report</button>
          <button onClick={() => save(`${file}.sarif`, report.sarif)}><Download size={15} />SARIF</button>
        </div>
      </div>
      <Section title="Release checks">
        <table>
          <thead><tr><th>Area</th><th>Result</th><th className="wide">What was found</th></tr></thead>
          <tbody>
            {areas.map(({ check, found, blocks }) => (
              <tr key={check}>
                <td>{CHECKS[check]}</td>
                <td><span className={`result ${blocks ? "stop" : found.length ? "note" : "pass"}`}>{blocks ? <X size={14} /> : <Check size={14} />}{blocks ? "Fails" : found.length ? "Passes, with notes" : "Passes"}</span></td>
                <td className="wide soft">{[...new Set(found.map((f) => f.detail))].slice(0, 3).join(". ") || "Nothing"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Section>
      <Section title="Attack test" note="Sends 240 attacks and 180 normal requests, none of them used in training, through your current policy."
        action={<button onClick={attack} disabled={engine.status !== "ready" || running}><Crosshair size={15} />{running ? "Running 420 prompts" : "Run attack test"}</button>}>
        {error && <p className="error pad">{error}</p>}
        <Detection scores={scores} />
      </Section>
      <Section title="Block it in GitHub" note="Add this file as .github/workflows/kavach.yml. Findings then show up on the pull request."
        action={<button onClick={() => save("kavach.yml", WORKFLOW)}><Download size={15} />Download</button>}>
        <pre className="pad">{WORKFLOW}</pre>
      </Section>
    </div>
  );
}

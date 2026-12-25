import { Download, ScrollText } from "lucide-react";
import { CHECKS, toJsonl } from "../policy";
import type { Decision } from "../types";
import { Badge, Card, Empty, save } from "../ui";

export default function Activity({ log }: { log: Decision[] }) {
  return (
    <Card title="Decisions" note="From this browser session. Message text is left out of the export, as it is in the server's log."
      action={log.length > 0 && <button onClick={() => save("decisions.jsonl", toJsonl(log))}><Download size={14} />Export JSONL</button>}>
      {log.length === 0 ? <Empty icon={ScrollText} title="No decisions yet">Checks you run in the Playground appear here.</Empty> : (
        <div className="scroll">
          <table>
            <thead><tr><th>Time</th><th>Decision</th><th>Reason</th><th>Basis</th><th>Model</th><th>Policy</th><th className="end">Time taken</th></tr></thead>
            <tbody>
              {log.map(({ id, at, model, verdict }) => (
                <tr key={id}>
                  <td className="num nowrap">{at.toLocaleTimeString()}</td>
                  <td><Badge action={verdict.action} /></td>
                  <td>{verdict.rules.map((r) => CHECKS[r.check]).join(", ") || <span className="soft">None</span>}</td>
                  <td className="soft">{verdict.rules[0]?.clauses.join("; ") || "None"}</td>
                  <td className="nowrap"><code>{model}</code></td><td><code>{verdict.version}</code></td>
                  <td className="end num nowrap">{verdict.ms} ms</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}

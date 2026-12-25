import { Boxes, Check, Plus, X } from "lucide-react";
import type { Component, Project } from "../types";
import { Empty, Section } from "../ui";

const KINDS: [Component["kind"], string][] = [
  ["model", "Models"], ["provider", "Providers and libraries"], ["framework", "Frameworks"], ["store", "Vector stores"], ["tool server", "Tool servers (MCP)"],
];

export default function Inventory({ project, onApprove }: { project: Project; onApprove: (model: string) => void }) {
  const { components } = project.report;
  if (!components.length) return <div className="page"><Empty icon={Boxes} title="No AI found">This project doesn't seem to use a model.</Empty></div>;
  return (
    <div className="page">
      {KINDS.map(([kind, title]) => {
        const items = components.filter((c) => c.kind === kind);
        if (!items.length) return null;
        return (
          <Section key={kind} title={title}>
            <table>
              <tbody>
                {[...new Set(items.map((c) => c.name))].map((name) => {
                  const uses = items.filter((c) => c.name === name);
                  const { approved } = uses[0];
                  return (
                    <tr key={name}>
                      <td className="name">{kind === "model" ? <code>{name}</code> : name}</td>
                      <td className="soft"><code>{uses.map((c) => `${c.path}:${c.line}`).slice(0, 3).join(", ")}{uses.length > 3 && ` and ${uses.length - 3} more`}</code></td>
                      {kind === "model" && (
                        <td className="end">{approved
                          ? <span className="result pass"><Check size={14} />Approved</span>
                          : <><span className="result stop"><X size={14} />Not approved</span><button onClick={() => onApprove(name)}><Plus size={14} />Approve</button></>}</td>
                      )}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </Section>
        );
      })}
    </div>
  );
}

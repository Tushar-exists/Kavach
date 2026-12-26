import { Boxes, Check, Plus, X } from "lucide-react";
import { systemMap, type SystemMap } from "../map";
import type { Component, Project } from "../types";
import { Button, Empty, Section, Tag } from "../ui";

const KINDS: [Component["kind"], string][] = [
  ["model", "Models"], ["provider", "Providers and libraries"], ["framework", "Frameworks"], ["store", "Vector stores"], ["tool server", "Tool servers (MCP)"],
];
const ROW = 40;

export default function Inventory({ project, onApprove }: { project: Project; onApprove: (model: string) => void }) {
  const { components } = project.report;
  if (!components.length) return <Empty icon={Boxes} title="No AI found">This project doesn't seem to use a model.</Empty>;
  const map = systemMap(project.report);
  return (
    <>
      {map.links.length > 0 && <Section title="Which code calls which model" action={<ul className="flex gap-5 text-[13px] text-soft"><li className="flex items-center gap-2"><i className="h-0.5 w-5 bg-safe" />Protected</li><li className="flex items-center gap-2"><i className="w-5 border-t-2 border-dashed border-soft" />Unprotected</li><li className="flex items-center gap-2"><i className="h-0.5 w-5 bg-stop" />Not approved</li></ul>}><Calls map={map} /></Section>}
      <div className="mt-10 grid grid-cols-[minmax(0,1fr)] gap-x-12 gap-y-10 lg:grid-cols-[repeat(2,minmax(0,1fr))]">
        {KINDS.map(([kind, title]) => {
          const items = components.filter((c) => c.kind === kind);
          if (!items.length) return null;
          return (
            <section key={kind} className="min-w-0">
              <h2 className="mb-2 text-base font-semibold">{title}</h2>
              <ul>{[...new Set(items.map((c) => c.name))].map((name) => {
                const uses = items.filter((c) => c.name === name);
                return (
                  <li key={name} className="flex min-h-13 items-center gap-3 border-t border-line py-2">
                    <span className="min-w-0"><span className={`block truncate font-medium ${kind === "model" ? "font-mono text-[12.5px]" : ""}`}>{name}</span><span className="block truncate text-[13px] text-soft">{[...new Set(uses.map((c) => c.path.split("/").at(-1)))].join(", ")}</span></span>
                    {kind === "model" && <span className="ml-auto flex shrink-0 items-center gap-2">{uses[0].approved ? <Tag tone="pass" icon={Check}>Approved</Tag> : <><Tag tone="stop" icon={X}>Not approved</Tag><Button icon={Plus} onClick={() => onApprove(name)}>Approve</Button></>}</span>}
                  </li>
                );
              })}</ul>
            </section>
          );
        })}
      </div>
    </>
  );
}

const COLORS = { gateway: "var(--color-safe)", around: "var(--color-soft)", local: "var(--color-soft)" };
function Calls({ map }: { map: SystemMap }) {
  const tall = Math.max(map.files.length, map.targets.length) * ROW;
  return (
    <div className="grid grid-cols-[minmax(0,1fr)_minmax(48px,1fr)_minmax(0,1fr)] rounded-lg border border-line p-4">
      <ul>{map.files.map((file) => <li key={file} title={file} className="flex h-10 items-center justify-end"><code className="truncate">{file.split("/").at(-1)}</code></li>)}</ul>
      <svg className="mx-3 w-[calc(100%-24px)]" height={tall} viewBox={`0 0 100 ${tall}`} preserveAspectRatio="none" aria-hidden="true">{map.links.map(({ from, to }) => {
        const [y1, y2] = [from, to].map((row) => ROW * (row + 0.5));
        const { approved, route } = map.targets[to];
        return <path key={`${from}-${to}`} d={`M0 ${y1}C50 ${y1} 50 ${y2} 100 ${y2}`} fill="none" stroke={approved ? COLORS[route] : "var(--color-stop)"} strokeWidth="2" strokeDasharray={approved && route === "around" ? "5 5" : undefined} vectorEffect="non-scaling-stroke" />;
      })}</svg>
      <ul>{map.targets.map(({ name, approved }) => <li key={name} title={name} className={`flex h-10 items-center ${approved ? "" : "text-stop"}`}><code className="truncate">{name}</code></li>)}</ul>
    </div>
  );
}

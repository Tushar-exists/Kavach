import { Boxes, Check, Plus, X } from "lucide-react";
import { systemMap, type SystemMap } from "../map";
import type { Component, Project } from "../types";
import { Button, Empty, Tag } from "../ui";

const KINDS: [Component["kind"], string][] = [
  ["model", "Models"], ["provider", "Providers and libraries"], ["framework", "Frameworks"], ["store", "Vector stores"], ["tool server", "Tool servers (MCP)"],
];
const ROW = 40;

export default function Inventory({ project, onApprove }: { project: Project; onApprove?: (model: string) => void }) {
  const { components } = project.report;
  if (!components.length) return <Empty icon={Boxes} title="No AI found">This project doesn't seem to use a model.</Empty>;
  const map = systemMap(project.report);
  return (
    <>
      <div className="grid grid-cols-[minmax(0,1fr)] gap-x-4 gap-y-8 lg:grid-cols-[repeat(2,minmax(0,1fr))]">
        {KINDS.map(([kind, title]) => {
          const items = components.filter((c) => c.kind === kind);
          if (!items.length) return null;
          return (
            <section key={kind} className="min-w-0">
              <h2 className="mb-3 text-[15px] leading-6 font-semibold">{title}</h2>
              <ul className="card">{[...new Set(items.map((c) => c.name))].map((name) => {
                const uses = items.filter((c) => c.name === name);
                return (
                  <li key={name} className="flex min-h-15 items-center gap-x-3 gap-y-2 max-sm:flex-wrap border-line px-5 py-2.5 not-first:border-t">
                    <span className="min-w-0 max-sm:basis-full"><span className={`block truncate font-medium ${kind === "model" ? "font-mono text-[12.5px]" : ""}`}>{name}</span><span className="block truncate text-[13px] text-soft">{[...new Set(uses.map((c) => c.path.split("/").at(-1)))].join(", ")}</span></span>
                    {kind === "model" && <span className="flex shrink-0 sm:ml-auto items-center gap-2">{uses[0].approved ? <Tag tone="pass" icon={Check}>Approved</Tag> : <><Tag tone="stop" icon={X}>Not approved</Tag>{onApprove && <Button icon={Plus} onClick={() => onApprove(name)}>Approve</Button>}</>}</span>}
                  </li>
                );
              })}</ul>
            </section>
          );
        })}
      </div>
      {map.links.length > 0 && <details className="mt-8"><summary className="w-fit text-soft underline underline-offset-4 hover:text-ink">See which code calls which model</summary><div className="pt-4"><Calls map={map} /></div></details>}
    </>
  );
}

const COLORS = { gateway: "var(--color-safe)", around: "var(--color-soft)", local: "var(--color-soft)" };
function Calls({ map }: { map: SystemMap }) {
  const tall = Math.max(map.files.length, map.targets.length) * ROW;
  return (
    <div className="grid grid-cols-[minmax(0,1fr)_minmax(48px,1fr)_minmax(0,1fr)] card p-6">
      <ul>{map.files.map((file) => <li key={file} title={file} className="flex h-[40px] items-center justify-end"><code className="truncate">{file.split("/").at(-1)}</code></li>)}</ul>
      <svg className="mx-3 w-[calc(100%-24px)]" height={tall} viewBox={`0 0 100 ${tall}`} preserveAspectRatio="none" aria-hidden="true">{map.links.map(({ from, to }) => {
        const [y1, y2] = [from, to].map((row) => ROW * (row + 0.5));
        const { approved, route } = map.targets[to];
        return <path key={`${from}-${to}`} d={`M0 ${y1}C50 ${y1} 50 ${y2} 100 ${y2}`} fill="none" stroke={approved ? COLORS[route] : "var(--color-stop)"} strokeWidth="2" strokeDasharray={approved && route === "around" ? "5 5" : undefined} vectorEffect="non-scaling-stroke" />;
      })}</svg>
      <ul>{map.targets.map(({ name, approved }) => <li key={name} title={name} className={`flex h-[40px] items-center ${approved ? "" : "text-stop"}`}><code className="truncate">{name}</code></li>)}</ul>
    </div>
  );
}

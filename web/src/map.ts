import type { Report } from "./types";

export type Route = "gateway" | "around" | "local";
export interface Target {
  name: string;
  approved: boolean;
  route: Route;
}
export interface SystemMap {
  files: string[];
  targets: Target[];
  links: { from: number; to: number }[];
}

const ROWS = 9;

/** Which files use which models, and whether each call is seen by the gateway. */
export function systemMap(report: Report): SystemMap {
  const models = report.components.filter((c) => c.kind === "model");
  const around = report.findings.some((f) => f.rule === "KV-SCAN-03");
  const files = [...new Set(models.map((m) => m.path))].slice(0, ROWS);
  const names = [...new Set(models.map((m) => m.name))].slice(0, ROWS);
  const targets = names.map((name): Target => ({
    name,
    approved: models.find((m) => m.name === name)!.approved !== false,
    route: name.includes("/") ? "local" : around ? "around" : "gateway",
  }));
  const pairs = new Set(models.map((m) => `${files.indexOf(m.path)},${names.indexOf(m.name)}`));
  const links = [...pairs].map((pair) => pair.split(",").map(Number)).filter(([a, b]) => a >= 0 && b >= 0)
    .map(([from, to]) => ({ from, to }));
  return { files, targets, links };
}

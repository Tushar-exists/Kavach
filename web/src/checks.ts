import type { Report } from "./types";

const LEVELS = ["low", "medium", "high", "critical"];

export const blocks = (report: Report, severity: string) => LEVELS.indexOf(severity) >= LEVELS.indexOf(report.fail_on);

export interface Check {
  check: string;
  found: number;
  blocks: number;
}

/** Every check the scan ran, with the ones that stop the release first. */
export const checksOf = (report: Report): Check[] =>
  [...new Set(Object.values(report.rules).map((rule) => rule.check))].map((check) => {
    const found = report.findings.filter((f) => report.rules[f.rule].check === check);
    return { check, found: found.length, blocks: found.filter((f) => blocks(report, f.severity)).length };
  }).sort((a, b) => b.blocks - a.blocks || b.found - a.found);

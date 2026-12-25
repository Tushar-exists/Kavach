const assert = require("node:assert");
const { test } = require("node:test");
const { byFile } = require("./report");

const rules = { R1: { title: "Bad model", fix: "Use another" } };
const finding = { path: "a.py", line: 3, rule: "R1", detail: "x", severity: "high", clauses: ["LLM03"] };

test("findings are grouped by file with lines counted from zero", () => {
  const files = byFile({ rules, findings: [finding, { ...finding, line: 5 }] });
  assert.deepEqual(files.get("a.py").map((d) => d.line), [2, 4]);
  assert.match(files.get("a.py")[0].message, /Bad model[^]*Use another[^]*LLM03/);
});

test("a project-wide finding is shown on the policy", () => {
  assert.equal(byFile({ rules, findings: [{ ...finding, path: "", line: 0 }] }).get("policy.yaml")[0].line, 0);
});

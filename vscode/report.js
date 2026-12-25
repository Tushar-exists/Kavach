const LEVEL = { critical: 0, high: 0, medium: 1, low: 2 }; // VS Code's error, warning, information

/** Groups the scanner's findings by file, ready to show as editor diagnostics. */
exports.byFile = ({ findings, rules }) => {
  const files = new Map();
  for (const { path, line, rule, detail, severity, clauses } of findings) {
    const file = path || "policy.yaml";
    const { title, fix } = rules[rule];
    const message = [`${title}. ${detail}.`, fix, clauses.join("; ")].filter(Boolean).join("\n");
    files.set(file, [...(files.get(file) ?? []), { line: Math.max(0, line - 1), level: LEVEL[severity], rule, message }]);
  }
  return files;
};

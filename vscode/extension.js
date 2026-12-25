const { execFile } = require("node:child_process");
const { join } = require("node:path");
const vscode = require("vscode");
const { byFile } = require("./report");

function scan(folder, diagnostics, status) {
  const root = folder.uri.fsPath;
  const python = vscode.workspace.getConfiguration("kavach").get("python");
  const command = ["-m", "kavach", "scan", root, "--format", "json", "--report-only"];
  execFile(python, command, { maxBuffer: 64e6 }, (error, output, problem) => {
    if (error) {
      status.text = "$(shield) Kavach: scan failed";
      status.tooltip = problem || error.message;
      return;
    }
    const report = JSON.parse(output);
    diagnostics.clear();
    for (const [file, items] of byFile(report)) {
      const shown = items.map(({ line, level, rule, message }) => {
        const range = new vscode.Range(line, 0, line, Number.MAX_SAFE_INTEGER);
        return Object.assign(new vscode.Diagnostic(range, message, level), { source: "Kavach", code: rule });
      });
      diagnostics.set(vscode.Uri.file(join(root, file)), shown);
    }
    const count = report.findings.length;
    status.text = `$(shield) Kavach: ${count ? `${count} to review` : "clear"}`;
    status.tooltip = report.ready ? "Ready to release" : "Not ready to release";
  });
}

exports.activate = ({ subscriptions }) => {
  const diagnostics = vscode.languages.createDiagnosticCollection("kavach");
  const status = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left);
  status.command = "kavach.scan";
  status.text = "$(shield) Kavach";
  status.show();

  const scanAll = () => vscode.workspace.workspaceFolders?.forEach((f) => scan(f, diagnostics, status));
  subscriptions.push(
    diagnostics,
    status,
    vscode.commands.registerCommand("kavach.scan", scanAll),
    vscode.workspace.onDidSaveTextDocument((document) => {
      const folder = vscode.workspace.getWorkspaceFolder(document.uri);
      if (folder) scan(folder, diagnostics, status);
    }),
  );
  scanAll();
};

import { ArrowRight, FolderOpen, GitBranch, KeyRound } from "lucide-react";
import { lazy, Suspense, useRef, useState, type FormEvent } from "react";
import { systemMap } from "../map";
import { fromFolder, fromGitHub, repository } from "../source";
import type { Decision, Files, Project } from "../types";
import { Fallback, Level, Section } from "../ui";

const Flow = lazy(() => import("../Flow"));
const ROW = 40;

interface Props {
  project: Project;
  blocking: number;
  log: Decision[];
  ready: boolean;
  scanning: boolean;
  onOpen: (name: string, files: Files) => Promise<void>;
}

export default function Overview({ project, blocking, log, ready, scanning, onOpen }: Props) {
  const { report } = project;
  const map = systemMap(report);
  const tall = Math.max(5, map.files.length, map.targets.length) * ROW;
  const stopped = log.filter((d) => d.verdict.action === "block").length;
  const places = new Set(report.findings.map((f) => f.path)).size;
  const first = report.findings.slice(0, 5);

  return (
    <div className="page">
      <Connect ready={ready} onOpen={onOpen} />

      <div className="verdict">
        <h2>{blocking ? `${project.name} isn't ready to release` : `${project.name} is ready to release`}</h2>
        <p>{blocking ? `${blocking} of ${report.findings.length} findings have to be fixed first.` : report.findings.length ? `${report.findings.length} minor findings are left, none of them blocking.` : "Nothing to fix under this policy."}</p>
      </div>

      <ol className="stages">
        <Stage href="#development" name="Development" state={report.findings.length ? "open" : "done"}
          value={report.findings.length ? `${report.findings.length} findings in ${places} places` : "Clean"} about="Flagged in the editor as code is written" />
        <Stage href="#release" name="Pre-production" state={blocking ? "stop" : "done"}
          value={blocking ? `Blocked by ${blocking}` : "Gate is open"} about="The whole project checked before it ships" />
        <Stage href="#production" name="Production" state={log.length ? "done" : "idle"}
          value={log.length ? `${stopped} of ${log.length} requests blocked` : "No traffic yet"} about="Every request checked as it happens" />
      </ol>

      {map.targets.length > 0 && (
        <Section title="Where the project's AI calls go" note="Each line runs from a file to a model it uses.">
          <div className="flow" style={{ minHeight: tall }}>
            <ul>{map.files.map((file) => <li key={file} title={file}>{file.split("/").slice(-2).join("/")}</li>)}</ul>
            <div aria-hidden="true">
              <Fallback to={null}><Suspense fallback={null}><Flow map={map} tall={tall} busy={scanning} /></Suspense></Fallback>
            </div>
            <ul>{map.targets.map(({ name, approved }) => <li key={name} title={name} className={approved ? "" : "bad"}>{name}</li>)}</ul>
          </div>
          <ul className="legend">
            <li className="gateway">Through the gateway</li><li className="around">Around the gateway</li>
            <li className="local">Runs on your own machine</li><li className="bad">Model not approved</li>
          </ul>
        </Section>
      )}

      {first.length > 0 && (
        <Section title="Fix these first" action={<a className="link" href="#development">All findings<ArrowRight size={14} /></a>}>
          <table>
            <tbody>
              {first.map((f) => (
                <tr key={f.rule + f.path + f.line}>
                  <td><Level severity={f.severity} /></td>
                  <td>{report.rules[f.rule].title}</td>
                  <td className="soft">{f.detail}</td>
                  <td className="end"><code>{f.path ? `${f.path}:${f.line}` : "Whole project"}</code></td>
                </tr>
              ))}
            </tbody>
          </table>
        </Section>
      )}
    </div>
  );
}

const Stage = ({ href, name, value, about, state }: { href: string; name: string; value: string; about: string; state: string }) => (
  <li className={state}><a href={href}><b>{name}</b><strong>{value}</strong><span>{about}</span></a></li>
);

function Connect({ ready, onOpen }: Pick<Props, "ready" | "onOpen">) {
  const [input, setInput] = useState("");
  const [token, setToken] = useState("");
  const [secret, setSecret] = useState(false);
  const [note, setNote] = useState("");
  const [error, setError] = useState("");
  const folder = useRef<HTMLInputElement>(null);

  async function run(open: () => Promise<[string, Files]>) {
    setError("");
    try {
      const [name, files] = await open();
      setNote("Scanning");
      await onOpen(name, files);
    } catch (problem) {
      setError((problem as Error).message);
    }
    setNote("");
  }

  function connect(event: FormEvent) {
    event.preventDefault();
    const repo = repository(input);
    if (!repo) return setError("Enter a repository as owner/name, or paste its GitHub link.");
    setNote("Asking GitHub");
    run(async () => [repo, await fromGitHub(repo, token.trim(), setNote)]);
  }

  return (
    <form className="connect" onSubmit={connect}>
      <div className="field"><GitBranch size={16} />
        <input value={input} onChange={(e) => setInput(e.target.value)} placeholder="owner/repository or a GitHub link" aria-label="GitHub repository" spellCheck={false} />
      </div>
      {secret && (
        <div className="field"><KeyRound size={16} />
          <input type="password" value={token} onChange={(e) => setToken(e.target.value)} placeholder="Read-only access token" aria-label="GitHub access token" autoComplete="off" />
        </div>
      )}
      <button className="primary" disabled={!ready || !!note}>{note || (ready ? "Scan repository" : "Engine starting")}</button>
      <button type="button" disabled={!ready || !!note} onClick={() => folder.current?.click()}><FolderOpen size={15} />Open a folder</button>
      <input ref={folder} type="file" hidden {...{ webkitdirectory: "" }} onChange={(e) => {
        const chosen = e.target.files;
        if (chosen?.length) run(async () => { const { name, files } = await fromFolder(chosen); return [name, files]; });
      }} />
      <p role="status" className={error ? "error" : ""}>
        {error || "Code is read inside your browser and isn't uploaded anywhere."}
        {!secret && <button type="button" className="link" onClick={() => setSecret(true)}>Private repository?</button>}
      </p>
    </form>
  );
}

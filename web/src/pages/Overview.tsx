import { Activity, ArrowRight, Check, FolderOpen, GitBranch, KeyRound, Lock, Package, SquareCode, type LucideIcon } from "lucide-react";
import { lazy, Suspense, useRef, useState, type FormEvent } from "react";
import { systemMap, type SystemMap } from "../map";
import { fromFolder, fromGitHub, repository } from "../source";
import type { Decision, Files, Project } from "../types";
import { Fallback, Section } from "../ui";

const Flow = lazy(() => import("../Flow"));
const ROW = 40;

interface Props {
  project: Project;
  blocking: number;
  log: Decision[];
  ready: boolean;
  scanning: boolean;
  onOpen: (name: string, files: Files) => Promise<void>;
  onFile: (path: string) => void;
}

export default function Overview({ project, blocking, log, ready, scanning, onOpen, onFile }: Props) {
  const { report } = project;
  const map = systemMap(report);
  const tall = Math.max(5, map.files.length, map.targets.length) * ROW;

  return (
    <div className="page">
      <Connect ready={ready} onOpen={onOpen} />

      <div className="verdict">
        <h2>{blocking ? `${blocking} to fix before ${project.name} can ship` : `${project.name} can ship`}</h2>
        {report.findings.length > 0 && <a className="button primary" href="#development">Start fixing<ArrowRight size={15} /></a>}
      </div>

      <ol className="stages">
        <Stage href="#development" name="Development" icon={SquareCode} count={report.findings.length} state={report.findings.length ? "open" : "done"} />
        <Stage href="#release" name="Pre-production" icon={Package} count={blocking} state={blocking ? "stop" : "done"} />
        <Stage href="#production" name="Production" icon={Activity} count={log.length} state={log.length ? "done" : "idle"} />
      </ol>

      {map.targets.length > 0 && (
        <Section title="AI calls" action={<ul className="legend">
          <li className="gateway">Protected</li><li className="around">Unprotected</li><li className="bad">Not approved</li>
        </ul>}>
          <div className="flow" style={{ minHeight: tall }}>
            <ul>{map.files.map((file) => <li key={file}><a href="#development" title={file} onClick={() => onFile(file)}>{file.split("/").at(-1)}</a></li>)}</ul>
            <div aria-hidden="true">
              <Fallback to={<Lines map={map} tall={tall} />}><Suspense fallback={null}><Flow map={map} tall={tall} busy={scanning} /></Suspense></Fallback>
            </div>
            <ul>{map.targets.map(({ name, approved }) => <li key={name}><a href="#inventory" title={name} className={approved ? "" : "bad"}>{name}</a></li>)}</ul>
          </div>
        </Section>
      )}
    </div>
  );
}

/** The same map without WebGL. */
const Lines = ({ map, tall }: { map: SystemMap; tall: number }) => (
  <svg viewBox={`0 0 100 ${tall}`} preserveAspectRatio="none">
    {map.links.map(({ from, to }) => {
      const [y1, y2] = [from, to].map((row) => ROW * (row + 0.5));
      const { approved, route } = map.targets[to];
      return <path key={`${from}-${to}`} className={approved ? route : "bad"} d={`M0 ${y1}C50 ${y1} 50 ${y2} 100 ${y2}`} />;
    })}
  </svg>
);

const Stage = ({ href, name, icon: Icon, count, state }: { href: string; name: string; icon: LucideIcon; count: number; state: string }) => (
  <li className={state}><a href={href}><Icon size={18} /><b>{name}</b><strong>{state === "done" && !count ? <Check size={26} aria-label="Clear" /> : count || "–"}</strong></a></li>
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
        <input value={input} onChange={(e) => setInput(e.target.value)} placeholder="Paste a GitHub link" aria-label="GitHub repository" spellCheck={false} />
      </div>
      {secret && (
        <div className="field"><KeyRound size={16} />
          <input type="password" value={token} onChange={(e) => setToken(e.target.value)} placeholder="Read-only access token" aria-label="GitHub access token" autoComplete="off" />
        </div>
      )}
      <button className="primary" disabled={!ready || !!note}>{note || (ready ? "Scan" : "Starting")}</button>
      <button type="button" disabled={!ready || !!note} onClick={() => folder.current?.click()}><FolderOpen size={15} />Folder</button>
      <input ref={folder} type="file" hidden {...{ webkitdirectory: "" }} onChange={(e) => {
        const chosen = e.target.files;
        if (chosen?.length) run(async () => { const { name, files } = await fromFolder(chosen); return [name, files]; });
      }} />
      <p role="status" className={error ? "error" : ""}>
        {error || <><Lock size={13} />Stays in your browser</>}
        {!secret && <button type="button" className="link" onClick={() => setSecret(true)}>Private repo?</button>}
      </p>
    </form>
  );
}

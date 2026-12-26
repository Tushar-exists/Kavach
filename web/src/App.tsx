import { Activity, BookOpen, Boxes, CodeXml, LayoutDashboard, Menu, Package, ScrollText, SquareCode, Wrench, type LucideIcon } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import Development from "./pages/Development";
import Inventory from "./pages/Inventory";
import Overview from "./pages/Overview";
import PolicyPage from "./pages/Policy";
import Production from "./pages/Production";
import Release from "./pages/Release";
import Tools from "./pages/Tools";
import { change, read, START } from "./policy";
import sample from "./sample.json";
import type { Decision, Files, Project, Report, Verdict } from "./types";
import { Mark } from "./ui";
import { useEngine } from "./useEngine";

const PAGES = {
  overview: { name: "Overview", icon: LayoutDashboard },
  development: { name: "Development", icon: SquareCode },
  release: { name: "Pre-production", icon: Package },
  production: { name: "Production", icon: Activity },
  tools: { name: "Agent tools", icon: Wrench },
  policy: { name: "Policy", icon: ScrollText },
  inventory: { name: "AI inventory", icon: Boxes },
} satisfies Record<string, { name: string; icon: LucideIcon }>;
type Page = keyof typeof PAGES;
const GROUPS: Page[][] = [["overview"], ["development", "release", "production"], ["tools", "policy", "inventory"]];
const REPO = "https://github.com/Tushar-exists/Kavach";
const LEVELS = ["low", "medium", "high", "critical"];

const current = (): Page => {
  const hash = location.hash.slice(1);
  return hash in PAGES ? (hash as Page) : "overview";
};

export default function App() {
  const engine = useEngine();
  const { status, progress, call } = engine;
  const [page, setPage] = useState<Page>(current);
  const [open, setOpen] = useState(false);
  const [text, setText] = useState(START);
  const [version, setVersion] = useState("");
  const [error, setError] = useState("");
  const [project, setProject] = useState<Project>(sample as unknown as Project);
  const [scanning, setScanning] = useState(false);
  const [log, setLog] = useState<Decision[]>([]);
  const [file, setFile] = useState("");

  useEffect(() => {
    const follow = () => { setPage(current()); setOpen(false); };
    addEventListener("hashchange", follow);
    return () => removeEventListener("hashchange", follow);
  }, []);
  useEffect(() => { document.title = `${PAGES[page].name} · Kavach`; }, [page]);

  // A changed policy is checked, then the open project is judged again under it.
  const { name, files } = project;
  useEffect(() => {
    if (status !== "ready") return;
    let stale = false;
    const timer = setTimeout(async () => {
      const answer = await call<{ version?: string; error?: string }>("validate", text);
      if (stale) return;
      setError(answer.error ?? "");
      setVersion(answer.version ?? "");
      if (answer.error) return;
      const report = await call<Report>("scan", files, text, name);
      if (!stale) setProject({ name, files, report });
    }, 300);
    return () => { stale = true; clearTimeout(timer); };
  }, [text, status, call, name, files]);

  const openProject = useCallback(async (newName: string, newFiles: Files) => {
    setScanning(true);
    try {
      const own = newFiles["policy.yaml"];
      const valid = own && !(await call<{ error?: string }>("validate", own)).error;
      const report = await call<Report>("scan", newFiles, valid ? own : text, newName);
      if (valid) setText(own);
      setProject({ name: newName, files: newFiles, report });
    } finally {
      setScanning(false);
    }
  }, [call, text]);

  const send = useCallback(async (message: string, model: string) => {
    const at = new Date();
    const verdict = await call<Verdict>("check", message, model, text);
    setLog((old) => [{ id: at.getTime() + Math.random(), at, text: message, model, verdict }, ...old].slice(0, 200));
  }, [call, text]);

  const policy = read(text);
  const { report } = project;
  const blocking = report.findings.filter((f) => LEVELS.indexOf(f.severity) >= LEVELS.indexOf(report.fail_on)).length;
  const counts: Partial<Record<Page, number>> = { development: report.findings.length, release: blocking, production: log.length };

  return (
    <div className="shell">
      <nav className={open ? "open" : ""} aria-label="Main">
        <a className="brand" href="#overview"><Mark />Kavach</a>
        <button className="icon menu" aria-label="Menu" aria-expanded={open} onClick={() => setOpen(!open)}><Menu size={18} /></button>
        <div className="links">
          {GROUPS.map((group) => (
            <ul key={group[0]}>
              {group.map((id) => {
                const { name: label, icon: Icon } = PAGES[id];
                return <li key={id}><a href={`#${id}`} aria-current={page === id ? "page" : undefined}><Icon size={16} />{label}{!!counts[id] && <span className={id === "release" ? "alert" : ""}>{counts[id]}</span>}</a></li>;
              })}
            </ul>
          ))}
          <ul className="foot">
            <li><a href={`${REPO}/blob/main/docs/DESIGN.md`}><BookOpen size={16} />Design notes</a></li>
            <li><a href={REPO}><CodeXml size={16} />Source code</a></li>
          </ul>
        </div>
      </nav>
      <main>
        <header className="top">
          <h1>{PAGES[page].name}</h1>
          <span className="project">{name}{name === sample.name && files === (sample.files as unknown as Files) && <em>Example</em>}</span>
          <span className={`status ${status}`}>{status === "ready" ? "Ready" : status === "loading" ? progress : "Python couldn't start in this browser"}</span>
        </header>
        {page === "overview" && <Overview project={project} blocking={blocking} log={log} ready={status === "ready"} scanning={scanning} onOpen={openProject} onFile={setFile} />}
        {page === "development" && <Development key={file} project={project} file={file} />}
        {page === "release" && <Release project={project} policy={text} blocking={blocking} engine={engine} onFile={setFile} />}
        {page === "production" && policy && <Production policy={policy} log={log} ready={status === "ready" && !error} onSend={send} />}
        {page === "production" && !policy && <p className="page">The policy file has a mistake. Fix it on the Policy page first.</p>}
        {page === "tools" && policy && <Tools project={project} policy={policy} text={text} engine={engine} onRule={(tool, rule) => setText(change(text, ["tools", "rules", tool], rule))} />}
        {page === "tools" && !policy && <p className="page">The policy file has a mistake. Fix it on the Policy page first.</p>}
        {page === "policy" && <PolicyPage text={text} policy={policy} error={error} version={version} onChange={setText} />}
        {page === "inventory" && <Inventory project={project} onApprove={(model) => policy && setText(change(text, ["models", "allow"], [...policy.allow, model]))} />}
      </main>
    </div>
  );
}

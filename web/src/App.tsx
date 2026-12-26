import { Bot, Compass, FolderGit2, ScanSearch, ScrollText, TriangleAlert } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useCallback, useEffect, useState } from "react";
import { blocks } from "./checks";
import { Palette, ScanDialog, type Command } from "./Dialogs";
import { key } from "./Finding";
import { SPRING } from "./motion";
import Agents, { type AgentView } from "./pages/Agents";
import Home from "./pages/Home";
import Rules from "./pages/Policy";
import ProjectPage from "./pages/Project";
import { change, read, START } from "./policy";
import sample from "./sample.json";
import { Tour } from "./Tour";
import type { Decision, Files, Project, Report, Verdict } from "./types";
import { Empty, look, Mark } from "./ui";
import { useEngine } from "./useEngine";

type Page = "home" | "project" | "agents" | "rules";
const PAGES = [{ id: "project", name: "Project", icon: FolderGit2 }, { id: "agents", name: "Agents", icon: Bot }, { id: "rules", name: "Rules", icon: ScrollText }] as const;
/** Addresses that lead into a page. The older ones are still linked from outside. */
const PLACES: Record<string, [Page, AgentView?]> = {
  project: ["project"], agents: ["agents", "agents"], try: ["agents", "try"], message: ["agents", "message"], rules: ["rules"],
  overview: ["project"], development: ["project"], release: ["project"], inventory: ["project"], tools: ["agents", "try"], production: ["agents", "message"], policy: ["rules"],
};
const current = () => PLACES[location.hash.slice(1)] ?? ["home"];

export default function App() {
  const engine = useEngine();
  const { status, call } = engine;
  const [[page, view = "agents"], setPlace] = useState(current);
  const [dialog, setDialog] = useState<"" | "scan" | "search">("");
  const [text, setText] = useState(START);
  const [error, setError] = useState("");
  const [project, setProject] = useState<Project>(sample as unknown as Project);
  const [log, setLog] = useState<Decision[]>([]);
  const [finding, setFinding] = useState("");
  const [touring, setTouring] = useState(false);

  useEffect(() => {
    const follow = () => { setPlace(current()); scrollTo(0, 0); };
    const shortcut = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") { event.preventDefault(); setDialog("search"); }
    };
    addEventListener("hashchange", follow);
    addEventListener("keydown", shortcut);
    return () => { removeEventListener("hashchange", follow); removeEventListener("keydown", shortcut); };
  }, []);
  useEffect(() => { document.title = page === "home" ? "Kavach: stop your AI from obeying strangers" : `${PAGES.find((p) => p.id === page)!.name} · Kavach`; }, [page]);

  // A changed policy is checked, then the open project is judged again under it.
  const { name, files } = project;
  useEffect(() => {
    if (status !== "ready") return;
    let stale = false;
    const timer = setTimeout(async () => {
      const answer = await call<{ error?: string }>("validate", text);
      if (stale) return;
      setError(answer.error ?? "");
      if (answer.error) return;
      const report = await call<Report>("scan", files, text, name);
      if (!stale) setProject({ name, files, report });
    }, 300);
    return () => { stale = true; clearTimeout(timer); };
  }, [text, status, call, name, files]);

  const openProject = useCallback(async (newName: string, newFiles: Files) => {
    const own = newFiles["policy.yaml"];
    const valid = own && !(await call<{ error?: string }>("validate", own)).error;
    const report = await call<Report>("scan", newFiles, valid ? own : text, newName);
    if (valid) setText(own);
    setFinding("");
    setProject({ name: newName, files: newFiles, report });
    location.hash = "project";
  }, [call, text]);

  const send = useCallback(async (message: string, model: string) => {
    const at = new Date();
    const verdict = await call<Verdict>("check", message, model, text);
    setLog((old) => [{ id: at.getTime() + Math.random(), at, text: message, model, verdict }, ...old].slice(0, 200));
  }, [call, text]);

  const policy = read(text);
  const { report } = project;
  const blocking = report.findings.filter((f) => blocks(report, f.severity)).length;
  const isSample = files === (sample.files as unknown as Files);
  const scan = () => setDialog("scan");
  const tour = () => setTouring(true);
  const commands: Command[] = [
    ...PAGES.map((p) => ({ name: p.name, group: "Page", icon: p.icon, run: () => { location.hash = p.id; } })),
    { name: "Scan a project", group: "Action", icon: ScanSearch, run: scan },
    { name: "Take the tour", group: "Action", icon: Compass, run: tour },
    ...report.findings.map((f) => ({ name: report.rules[f.rule].title, group: f.path.split("/").at(-1) || "Project", icon: TriangleAlert, run: () => { setFinding(key(f)); location.hash = "project"; } })),
  ];

  const overlays = (
    <>
      <AnimatePresence>
        {dialog === "scan" && <ScanDialog key="scan" ready={status === "ready"} onOpen={openProject} onClose={() => setDialog("")} />}
        {dialog === "search" && <Palette key="search" commands={commands} onClose={() => setDialog((d) => (d === "search" ? "" : d))} />}
      </AnimatePresence>
      <AnimatePresence>{touring && <Tour onClose={() => setTouring(false)} />}</AnimatePresence>
    </>
  );
  if (page === "home") return <><Home project={project} blocking={blocking} onScan={scan} onTour={tour} />{overlays}</>;

  return (
    <>
      <header className="sticky top-0 z-20 border-b border-line bg-white">
        <nav aria-label="Main" className="mx-auto flex h-14 max-w-[960px] items-center gap-1 px-5">
          <a href="#home" aria-label="Kavach home" className="mr-4 flex items-center gap-2 text-[16px] font-semibold tracking-[-0.02em]"><Mark /><span className="max-sm:hidden">Kavach</span></a>
          {PAGES.map((p) => <a key={p.id} href={`#${p.id}`} aria-current={p.id === page ? "page" : undefined} className="relative flex h-14 items-center px-3 text-soft transition-colors duration-150 hover:text-ink aria-[current]:font-medium aria-[current]:text-ink">{p.name}{p.id === page && <motion.i layoutId="nav" className="absolute inset-x-3 -bottom-px h-0.5 bg-ink" transition={SPRING} />}</a>)}
          <button className="ml-auto text-soft hover:text-ink" onClick={tour}>Tour</button>
        </nav>
      </header>
      <main key={page} className="mx-auto max-w-[960px] animate-step px-5 pt-9 pb-24">
        {status === "failed" && <p role="alert" className="mb-6 rounded-[10px] bg-stop/8 px-4 py-3 text-[#b81f13]">Python couldn't start in this browser, so you can look around but not scan or test.</p>}
        {page === "project" && <ProjectPage project={project} sample={isSample} blocking={blocking} policy={text} chosen={finding} onChoose={setFinding} onScan={scan} onApprove={(model) => policy && setText(change(text, ["models", "allow"], [...policy.allow, model]))} />}
        {page === "agents" && <Agents view={view} policy={policy} text={text} engine={engine} ready={status === "ready" && !error} log={log} onSend={send} broken={<Empty icon={ScrollText} title="Your rules have a mistake"><a className={look()} href="#rules">Fix it</a></Empty>} />}
        {page === "rules" && <Rules text={text} policy={policy} error={error} project={project} engine={engine} onChange={setText} />}
      </main>
      {overlays}
    </>
  );
}

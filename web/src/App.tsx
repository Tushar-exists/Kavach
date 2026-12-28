import { AnimatePresence, motion } from "motion/react";
import { useCallback, useEffect, useState } from "react";
import { blocks } from "./checks";
import { ScanDialog } from "./Dialogs";
import { ask, LIVE, useAgents, useExample, type Link } from "./live";
import { SPRING } from "./motion";
import Agents from "./pages/Agents";
import Docs from "./pages/Docs";
import Home from "./pages/Home";
import Rules from "./pages/Policy";
import ProjectPage, { Pick } from "./pages/Project";
import { change, read, START } from "./policy";
import sample from "./sample.json";
import type { Files, Project, Report } from "./types";
import { Command, look, Mark } from "./ui";
import { useEngine } from "./useEngine";

type Page = "home" | "agents" | "project" | "rules" | "docs";
const PAGES = [["agents", "Agents"], ["project", "Project"], ["rules", "Rules"], ["docs", "Docs"]] as const;
/** On the website the other pages are a demo, and someone reading the docs needs one way there. */
const READING = [["agents", "Demo"], ["docs", "Docs"]] as const;
/** Older addresses are still linked from outside. */
const PLACES: Record<string, Page> = {
  install: "home", docs: "docs", agents: "agents", project: "project", rules: "rules",
  tools: "agents", try: "agents", message: "agents", production: "agents", overview: "project", development: "project", release: "project", inventory: "project", policy: "rules",
};
const current = (): Page => PLACES[location.hash.slice(1).split("/")[0]] ?? (LIVE ? "agents" : "home");
const useLive = LIVE ? useAgents : useExample;

export default function App() {
  const { status, call } = useEngine();
  const agents = useLive();
  const [page, setPage] = useState(current);
  const [reading, setReading] = useState("");
  const [scanning, setScanning] = useState(false);
  const [text, setText] = useState(LIVE ? "" : START);
  const [saved, setSaved] = useState(true);
  const [error, setError] = useState("");
  const [project, setProject] = useState<Project | null>(LIVE ? null : (sample as unknown as Project));
  const [finding, setFinding] = useState("");
  const waiting = agents.waiting.length;

  useEffect(() => {
    const follow = () => {
      const next = current();
      setPage(next);
      setReading(location.hash.slice("#docs/".length));
      if (next === "docs") return; // it knows which part was asked for
      const install = location.hash === "#install" && next === "home";
      setTimeout(() => (install ? document.getElementById("install")?.scrollIntoView() : scrollTo(0, 0)), install ? 80 : 0);
    };
    follow();
    addEventListener("hashchange", follow);
    return () => removeEventListener("hashchange", follow);
  }, []);
  useEffect(() => {
    const name = page === "home" ? "Kavach: the safety switch for AI" : `${PAGES.find(([id]) => id === page)![1]} · Kavach`;
    document.title = LIVE && waiting ? `(${waiting}) Waiting for you · Kavach` : name;
  }, [page, waiting]);
  const on = agents.link === "on";
  useEffect(() => { if (LIVE && on) ask<{ text: string }>("rules").then((r) => setText(r.text), () => {}); }, [on]);

  const edit = (next: string) => { setText(next); setSaved(false); };
  useEffect(() => {
    if (saved) return;
    let stale = false;
    const timer = setTimeout(async () => {
      if (status !== "ready") return;
      const answer = await (LIVE ? ask<{ error?: string }>("rules", { text }, "PUT") : call<{ error?: string }>("validate", text)).catch((problem: Error) => ({ error: problem.message }));
      if (stale) return;
      setError(answer.error ?? "");
      setSaved(!answer.error);
    }, 300);
    return () => { stale = true; clearTimeout(timer); };
  }, [text, saved, status, call]);

  // The open project is judged again under changed rules, unless it brought its own.
  const { name, files, own, path } = project ?? {};
  useEffect(() => {
    if (status !== "ready" || !saved || !name || !files || own || !text) return;
    let stale = false;
    call<Report>("scan", files, text, name).then((report) => { if (!stale) setProject({ name, files, report, path }); }, () => {});
    return () => { stale = true; };
  }, [text, saved, status, call, name, files, own, path]);

  const openProject = useCallback(async (newName: string, newFiles: Files, path?: string) => {
    const brought = newFiles["policy.yaml"];
    const own = brought && !(await call<{ error?: string }>("validate", brought)).error ? brought : undefined;
    const report = await call<Report>("scan", newFiles, own ?? text, newName);
    setFinding("");
    setProject({ name: newName, files: newFiles, report, own, path });
    location.hash = "project";
  }, [call, text]);
  const openFolder = async (path: string) => { const found = await ask<{ name: string; path: string; files: Files }>("folder", { path }); await openProject(found.name, found.files, found.path); };

  const policy = read(text);
  const blocking = project ? project.report.findings.filter((f) => blocks(project.report, f.severity)).length : 0;
  const scan = () => setScanning(true);
  const dialog = <AnimatePresence>{scanning && <ScanDialog key="scan" ready={status === "ready"} onOpen={openProject} onClose={() => setScanning(false)} />}</AnimatePresence>;
  if (page === "home") return <><Home project={project!} blocking={blocking} onScan={scan} />{dialog}</>;

  return (
    <>
      <header className="sticky top-0 z-20 border-b border-line bg-white">
        <nav aria-label="Main" className={`mx-auto flex h-14 items-center gap-1 px-5 ${page === "docs" ? "max-w-[1020px]" : "max-w-[880px]"}`}>
          <a href={LIVE ? "#agents" : "#home"} aria-label="Kavach home" className="mr-4 flex items-center gap-2 text-[16px] font-semibold tracking-[-0.02em]"><Mark /><span className="max-sm:hidden">Kavach</span></a>
          {(!LIVE && page === "docs" ? READING : PAGES).map(([id, title]) => <a key={id} href={`#${id}`} aria-current={id === page ? "page" : undefined} className="relative flex h-14 items-center gap-1.5 px-3 text-soft transition-colors duration-150 hover:text-ink aria-[current]:font-medium aria-[current]:text-ink">{title}{id === "agents" && waiting > 0 && (LIVE || page !== "docs") && <span className="grid h-5 min-w-5 place-items-center rounded-full bg-amber px-1 text-[12px] font-semibold text-ink tabular-nums" aria-label={`${waiting} waiting`}>{waiting}</span>}{id === page && <motion.i layoutId="nav" className="absolute inset-x-3 -bottom-px h-0.5 bg-ink" transition={SPRING} />}</a>)}
          {!LIVE && <a href="#install" className={`${look("main")} ml-auto max-sm:hidden!`}>Install</a>}
        </nav>
      </header>
      <main key={page} className={`mx-auto animate-step px-5 pt-9 pb-24 ${page === "docs" ? "max-w-[1020px]" : "max-w-[880px]"}`}>
        {page === "docs" ? <Docs at={reading} /> : agents.link !== "on" ? <Shut link={agents.link} /> : <>
          {status === "failed" && page !== "agents" && <p role="alert" className="mb-6 rounded-[10px] bg-stop/8 px-4 py-3 text-[#b81f13]">Python couldn't start in this browser, so you can look around but not scan.</p>}
          {page === "agents" && <Agents {...agents} />}
          {page === "project" && (project
            ? <ProjectPage project={project} sample={files === (sample.files as unknown as Files)} blocking={blocking} policy={own ?? text} chosen={finding} onChoose={setFinding} onScan={LIVE ? () => setProject(null) : scan} onApprove={own || !policy ? undefined : (model) => edit(change(text, ["models", "allow"], [...policy.allow, model]))} />
            : <Pick folders={agents.agents.map((a) => a.folder)} onFolder={openFolder} onGitHub={scan} />)}
          {page === "rules" && <Rules text={text} policy={policy} error={error} saved={saved} project={project} onChange={edit} />}
        </>}
      </main>
      {dialog}
    </>
  );
}

/** Kavach lets in only the window it opened itself, so an agent can't open one and press Allow. */
const Shut = ({ link }: { link: Link }) => link === "opening" ? null : (
  <section className="card mx-auto mt-[8vh] max-w-[480px] p-8"><h1 className="text-[22px] leading-8 font-semibold tracking-[-0.025em]">{link === "off" ? "Kavach isn't running" : "Open Kavach from your terminal"}</h1><p className="mt-1 mb-5 text-soft">{link === "off" ? "Start it again with this. Your agents can't reach their model until then." : "For your safety, this page only works in a window that Kavach opened itself."}</p><Command>kavach</Command></section>
);

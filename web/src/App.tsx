import { Activity, BookOpen, Boxes, Bot, ChevronsUpDown, CodeXml, DoorClosed, Gavel, House, Radio, ScanSearch, ScrollText, Search, SquareCode, TriangleAlert, type LucideIcon } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Palette, ScanDialog, type Command } from "./Dialogs";
import { key } from "./Finding";
import Agent from "./pages/Agent";
import Findings from "./pages/Findings";
import Gate from "./pages/Gate";
import Inventory from "./pages/Inventory";
import Overview from "./pages/Overview";
import PolicyPage from "./pages/Policy";
import Requests from "./pages/Requests";
import { change, read, START } from "./policy";
import sample from "./sample.json";
import type { Decision, Files, Project, Report, Verdict } from "./types";
import { Button, Empty, look, Mark } from "./ui";
import { useEngine } from "./useEngine";

type Page = "overview" | "development" | "release" | "tools" | "production" | "policy" | "inventory";
const SECTIONS: { name: string; icon: LucideIcon; pages: { id: Page; name: string; icon: LucideIcon }[] }[] = [
  { name: "Overview", icon: House, pages: [{ id: "overview", name: "Overview", icon: House }] },
  { name: "Build", icon: SquareCode, pages: [{ id: "development", name: "Findings", icon: ScanSearch }, { id: "release", name: "Release gate", icon: DoorClosed }] },
  { name: "Runtime", icon: Activity, pages: [{ id: "tools", name: "Agent test", icon: Bot }, { id: "production", name: "Requests", icon: Radio }] },
  { name: "Governance", icon: Gavel, pages: [{ id: "policy", name: "Policy", icon: ScrollText }, { id: "inventory", name: "AI inventory", icon: Boxes }] },
];
const PAGES = SECTIONS.flatMap((section) => section.pages);
const REPO = "https://github.com/Tushar-exists/Kavach";
const LEVELS = ["low", "medium", "high", "critical"];

const current = (): Page => PAGES.find((p) => p.id === location.hash.slice(1))?.id ?? "overview";

export default function App() {
  const engine = useEngine();
  const { status, progress, call } = engine;
  const [page, setPage] = useState<Page>(current);
  const [dialog, setDialog] = useState<"" | "scan" | "search">("");
  const [text, setText] = useState(START);
  const [version, setVersion] = useState("");
  const [error, setError] = useState("");
  const [project, setProject] = useState<Project>(sample as unknown as Project);
  const [log, setLog] = useState<Decision[]>([]);
  const [finding, setFinding] = useState("");

  useEffect(() => {
    const follow = () => { setPage(current()); scrollTo(0, 0); };
    const shortcut = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") { event.preventDefault(); setDialog("search"); }
    };
    addEventListener("hashchange", follow);
    addEventListener("keydown", shortcut);
    return () => { removeEventListener("hashchange", follow); removeEventListener("keydown", shortcut); };
  }, []);
  const section = SECTIONS.find((s) => s.pages.some((p) => p.id === page))!;
  useEffect(() => { document.title = `${PAGES.find((p) => p.id === page)!.name} · Kavach`; }, [page]);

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
    const own = newFiles["policy.yaml"];
    const valid = own && !(await call<{ error?: string }>("validate", own)).error;
    const report = await call<Report>("scan", newFiles, valid ? own : text, newName);
    if (valid) setText(own);
    setFinding("");
    setProject({ name: newName, files: newFiles, report });
    location.hash = "overview";
  }, [call, text]);

  const send = useCallback(async (message: string, model: string) => {
    const at = new Date();
    const verdict = await call<Verdict>("check", message, model, text);
    setLog((old) => [{ id: at.getTime() + Math.random(), at, text: message, model, verdict }, ...old].slice(0, 200));
  }, [call, text]);

  const policy = read(text);
  const { report } = project;
  const blocking = report.findings.filter((f) => LEVELS.indexOf(f.severity) >= LEVELS.indexOf(report.fail_on)).length;
  const isSample = files === (sample.files as unknown as Files);
  const commands: Command[] = [
    ...PAGES.map((p) => ({ name: p.name, group: "Page", icon: p.icon, run: () => { location.hash = p.id; } })),
    { name: "Scan a project", group: "Action", icon: ScanSearch, run: () => setDialog("scan") },
    ...report.findings.map((f) => ({ name: report.rules[f.rule].title, group: f.path.split("/").at(-1) || "Project", icon: TriangleAlert, run: () => { setFinding(key(f)); location.hash = "development"; } })),
  ];
  const broken = <Empty icon={ScrollText} title="The policy file has a mistake"><a className={look()} href="#policy">Fix it</a></Empty>;

  return (
    <div className="min-h-dvh md:pl-56">
      <nav aria-label="Main" className="fixed inset-y-0 left-0 z-20 flex w-56 flex-col border-r border-line bg-wash p-3 max-md:hidden">
        <a href="#overview" className="mb-4 flex h-9 items-center gap-2.5 px-2 text-lg font-semibold"><Mark />Kavach</a>
        <button onClick={() => setDialog("scan")} className="mb-5 flex items-center justify-between gap-2 rounded-md border border-line bg-white px-3 py-1.5 text-left transition-colors duration-100 hover:border-[#b9c5c7]">
          <span className="min-w-0"><span className="block truncate font-medium">{name}</span><span className="block text-[13px] leading-4 text-soft">{isSample ? "Example project" : `${report.files} files`}</span></span><ChevronsUpDown size={16} className="shrink-0 text-soft" />
        </button>
        <ul className="grid gap-0.5">{SECTIONS.map((s) => (
          <li key={s.name}><a href={`#${s.pages[0].id}`} aria-current={s === section ? "page" : undefined} className="flex h-9 items-center gap-3 rounded-md px-2.5 text-soft transition-colors duration-100 hover:text-ink aria-[current]:bg-white aria-[current]:font-medium aria-[current]:text-ink aria-[current]:shadow-[0_0_0_1px_var(--color-line)]"><s.icon size={17} />{s.name}</a></li>
        ))}</ul>
        <ul className="mt-auto grid gap-0.5 text-soft">
          <li><a className="flex h-9 items-center gap-3 px-2.5 hover:text-ink" href={`${REPO}/blob/main/docs/DESIGN.md`}><BookOpen size={17} />Design notes</a></li>
          <li><a className="flex h-9 items-center gap-3 px-2.5 hover:text-ink" href={REPO}><CodeXml size={17} />Source code</a></li>
        </ul>
      </nav>
      <nav aria-label="Main" className="fixed inset-x-0 bottom-0 z-20 grid grid-cols-4 border-t border-line bg-white pb-[env(safe-area-inset-bottom)] md:hidden">
        {SECTIONS.map((s) => <a key={s.name} href={`#${s.pages[0].id}`} aria-current={s === section ? "page" : undefined} className="flex h-16 flex-col items-center justify-center text-[12px] leading-5 text-soft aria-[current]:font-medium aria-[current]:text-ink"><s.icon size={20} />{s.name}</a>)}
      </nav>

      <header className="sticky top-0 z-10 flex h-14 items-center gap-6 border-b border-line bg-white px-4 md:px-8">
        <h1 className="flex items-center gap-2 text-base font-semibold"><Mark className="size-5 md:hidden" />{section.name}</h1>
        {section.pages.length > 1 && (
          <ul className="flex h-full gap-5">{section.pages.map((p) => <li key={p.id} className="h-full"><a href={`#${p.id}`} aria-current={p.id === page ? "page" : undefined} className="flex h-full items-center border-b-2 border-transparent whitespace-nowrap text-soft hover:text-ink aria-[current]:border-ink aria-[current]:font-medium aria-[current]:text-ink">{p.name}</a></li>)}</ul>
        )}
        <div className="ml-auto flex items-center gap-2">
          <span role="status" className="flex items-center gap-2 pr-2 text-[13px] text-soft max-lg:hidden"><i className={`size-2 rounded-full ${status === "ready" ? "bg-pass" : status === "failed" ? "bg-stop" : "bg-warn"}`} />{status === "ready" ? "Ready" : status === "failed" ? "Python couldn't start in this browser" : progress}</span>
          <Button icon={Search} onClick={() => setDialog("search")} aria-label="Search" className="text-soft max-md:w-9 max-md:px-0!"><span className="max-md:hidden">Search</span><kbd className="font-mono text-[11px] max-md:hidden">Ctrl K</kbd></Button>
          <Button icon={ScanSearch} onClick={() => setDialog("scan")} aria-label="Scan a project" className="max-md:w-9 max-md:px-0!"><span className="max-md:hidden">Scan a project</span></Button>
        </div>
      </header>

      <main className="mx-auto max-w-[1216px] px-4 pt-6 pb-28 md:px-8 md:pt-8 md:pb-16">
        {page === "overview" && <Overview project={project} blocking={blocking} chosen={finding} onChoose={setFinding} />}
        {page === "development" && <Findings project={project} chosen={finding} onChoose={setFinding} />}
        {page === "release" && <Gate project={project} policy={text} blocking={blocking} engine={engine} />}
        {page === "tools" && (policy ? <Agent project={project} policy={policy} text={text} engine={engine} onRule={(tool, rule) => setText(change(text, ["tools", "rules", tool], rule))} /> : broken)}
        {page === "production" && (policy ? <Requests policy={policy} log={log} ready={status === "ready" && !error} onSend={send} /> : broken)}
        {page === "policy" && <PolicyPage text={text} policy={policy} error={error} version={version} onChange={setText} />}
        {page === "inventory" && <Inventory project={project} onApprove={(model) => policy && setText(change(text, ["models", "allow"], [...policy.allow, model]))} />}
      </main>

      {dialog === "scan" && <ScanDialog ready={status === "ready"} onOpen={openProject} onClose={() => setDialog("")} />}
      {dialog === "search" && <Palette commands={commands} onClose={() => setDialog((d) => (d === "search" ? "" : d))} />}
    </div>
  );
}

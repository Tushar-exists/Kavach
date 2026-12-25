import { BookOpen, CodeXml, FlaskConical, Menu, ScrollText, ShieldCheck, SlidersHorizontal, type LucideIcon } from "lucide-react";
import { useEffect, useState } from "react";
import { START, toYaml } from "./policy";
import Activity from "./pages/Activity";
import Evaluation from "./pages/Evaluation";
import Playground from "./pages/Playground";
import Policy from "./pages/Policy";
import type { PolicyDraft } from "./types";
import { useKavach } from "./useKavach";

const PAGES = {
  playground: { name: "Playground", icon: ShieldCheck, about: "Send a request through your policy and see what reaches the model." },
  policy: { name: "Policy", icon: SlidersHorizontal, about: "Choose what Kavach enforces." },
  activity: { name: "Activity", icon: ScrollText, about: "Every decision, with the rule and clause behind it." },
  evaluation: { name: "Evaluation", icon: FlaskConical, about: "How well it works, and where it fails." },
} satisfies Record<string, { name: string; icon: LucideIcon; about: string }>;
type Page = keyof typeof PAGES;

const REPO = "https://github.com/Tushar-exists/Kavach";
const current = (): Page => {
  const hash = location.hash.slice(1);
  return hash in PAGES ? (hash as Page) : "playground";
};

export default function App() {
  const { status, progress, log, check } = useKavach();
  const [draft, setDraft] = useState<PolicyDraft>(START);
  const [page, setPage] = useState<Page>(current);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    const follow = () => { setPage(current()); setOpen(false); };
    addEventListener("hashchange", follow);
    return () => removeEventListener("hashchange", follow);
  }, []);
  useEffect(() => { document.title = `${PAGES[page].name} · Kavach`; }, [page]);

  return (
    <div className="shell">
      <nav className={open ? "open" : ""} aria-label="Main">
        <a className="brand" href="#playground">
          <svg viewBox="-1 -1.1 2 2.3" aria-hidden="true"><path d="M0-1C.3-.83.62-.75.86-.74V-.04C.86.5.46.86 0 1.06-.46.86-.86.5-.86-.04V-.74C-.62-.75-.3-.83 0-1Z" /></svg>Kavach
        </a>
        <button className="icon menu" aria-label="Menu" aria-expanded={open} onClick={() => setOpen(!open)}><Menu size={18} /></button>
        <ul>
          {(Object.keys(PAGES) as Page[]).map((id) => {
            const { name, icon: Icon } = PAGES[id];
            return <li key={id}><a href={`#${id}`} aria-current={page === id ? "page" : undefined}><Icon size={16} />{name}{id === "activity" && log.length > 0 && <small>{log.length}</small>}</a></li>;
          })}
        </ul>
        <ul className="foot">
          <li><a href={`${REPO}/blob/main/docs/DESIGN.md`}><BookOpen size={16} />Design notes</a></li>
          <li><a href={REPO}><CodeXml size={16} />Source code</a></li>
        </ul>
      </nav>
      <main>
        <header className="top">
          <div><h1>{PAGES[page].name}</h1><p>{PAGES[page].about}</p></div>
          <span className={`status ${status}`}>{status === "ready" ? "Engine ready" : status === "loading" ? "Engine starting" : "Engine unavailable"}</span>
        </header>
        <div className="page">
          <div hidden={page !== "playground"}>
            <Playground draft={draft} last={log[0] ?? null} status={status} progress={progress} onSend={(text, model) => check(text, model, toYaml(draft))} />
          </div>
          {page === "policy" && <Policy draft={draft} onChange={setDraft} />}
          {page === "activity" && <Activity log={log} />}
          {page === "evaluation" && <Evaluation />}
        </div>
      </main>
    </div>
  );
}

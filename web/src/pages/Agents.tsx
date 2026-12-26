import { Check, Copy, Download, Eye, EyeOff, Hand, Trash2, type LucideIcon } from "lucide-react";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";
import { readActivity, type Event } from "../gateway";
import type { Decision, Policy } from "../types";
import { Button, Choice, PageHead, save, Tag, type Tone } from "../ui";
import type { Engine } from "../useEngine";
import Attack from "./Agent";
import Message from "./Requests";

const APPS = { claude: "Claude Code", codex: "Codex", app: "Your app" } as const;
type App = keyof typeof APPS;
const LAST: Record<App, [string, string]> = {
  claude: ["Paste the lines it prints", "Then start claude in the same terminal. You stay signed in as you are now."],
  codex: ["Paste the block it prints", "It goes in ~/.codex/config.toml. Codex needs an OpenAI API key for this."],
  app: ["Paste the lines it prints", "They go in your app's environment. Its code stays the same."],
};
const DOES: [LucideIcon, string][] = [
  [EyeOff, "Hides keys and ID numbers from the model"], [Trash2, "Removes orders hidden in what it reads"], [Hand, "Holds risky commands"],
];
const INSTALL = "pip install git+https://github.com/Tushar-exists/Kavach.git";

export type AgentView = "agents" | "try" | "message";
interface Props {
  view: AgentView;
  policy: Policy | null;
  text: string;
  engine: Engine;
  ready: boolean;
  log: Decision[];
  onSend: (text: string, model: string) => Promise<void>;
  broken: ReactNode;
}

export default function Agents({ view, policy, text, engine, ready, log, onSend, broken }: Props) {
  return (
    <>
      <PageHead title="Agents" note="Every request goes through Kavach first." />
      <div className="mb-6"><Choice label="View" options={[["agents", "Connect"], ["try", "Try an attack"], ["message", "Try a message"]] as const} value={view} onChange={(next) => { location.hash = next; }} /></div>
      {view === "agents" ? <Connect policy={text} /> : !policy ? broken : view === "try" ? <Attack text={text} engine={engine} /> : <Message policy={policy} log={log} ready={ready} onSend={onSend} />}
    </>
  );
}

function Connect({ policy }: { policy: string }) {
  const [app, setApp] = useState<App>("claude");
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-x-14 gap-y-10 lg:grid-cols-[minmax(0,1fr)_260px]">
      <div>
        <section data-tour="connect" className="card p-6">
          <Choice label="What to connect" options={Object.entries(APPS) as [App, string][]} value={app} onChange={setApp} />
          <ol className="mt-6 grid gap-6">
            <Step n={1} title="Start Kavach" text="In a folder that holds your rules.">
              <Command>{INSTALL}</Command><Command>kavach serve</Command>
              <Button look="quiet" icon={Download} className="mt-1 -ml-3.5" onClick={() => save("policy.yaml", policy)}>Download your rules</Button>
            </Step>
            <Step n={2} title="Get a key" text={app === "app" ? "In the same folder, in a second terminal." : "In the same folder, in a second terminal. MCP is included."}><Command>{`kavach connect ${app}`}</Command></Step>
            <Step n={3} title={LAST[app][0]} text={LAST[app][1]} />
          </ol>
        </section>
        <Activity />
      </div>
      <ul className="grid gap-4 pt-2">{DOES.map(([Icon, what]) => <li key={what} className="flex gap-3 text-soft"><Icon size={17} className="mt-0.5 shrink-0 text-safe" />{what}</li>)}</ul>
    </div>
  );
}

const Step = ({ n, title, text, children }: { n: number; title: string; text: string; children?: ReactNode }) => (
  <li className="grid grid-cols-[24px_minmax(0,1fr)] gap-x-3"><span className="grid size-6 place-items-center rounded-full bg-ink/6 text-[13px] font-medium">{n}</span><div><h3 className="leading-6 font-medium">{title}</h3><p className="text-soft">{text}</p>{children && <div className="mt-2 grid grid-cols-[minmax(0,1fr)] justify-items-start gap-2">{children}</div>}</div></li>
);

function Command({ children }: { children: string }) {
  const [done, setDone] = useState(false);
  useEffect(() => { if (!done) return; const timer = setTimeout(() => setDone(false), 1500); return () => clearTimeout(timer); }, [done]);
  return (
    <div className="flex w-full items-center gap-2 rounded-[9px] bg-wash py-1 pr-1 pl-3.5"><code className="min-w-0 flex-1 overflow-x-auto whitespace-nowrap">{children}</code>
      <Button look="quiet" icon={done ? Check : Copy} aria-label={done ? "Copied" : `Copy ${children}`} onClick={() => navigator.clipboard.writeText(children).then(() => setDone(true), () => {})} /></div>
  );
}

const OUTCOMES: Record<string, [string, Tone]> = { allow: ["Allowed", "idle"], mask: ["Hidden", "safe"], remove: ["Removed", "warn"], hold: ["Held", "warn"], deny: ["Denied", "stop"], block: ["Blocked", "stop"], flag: ["Flagged", "warn"] };
const AGENTS: Record<string, string> = { "claude-code": "Claude Code", codex: "Codex", app: "Your app" };

function what(event: Event): string {
  const tool = event.tools?.[0];
  if (tool) return tool.reason ? `${tool.name}. ${tool.reason}` : tool.name;
  const hidden = Object.values(event.masked ?? {}).reduce((a, b) => a + b, 0);
  if (event.action === "remove") return "Orders hidden in what it read";
  if (hidden) return `${hidden} private ${hidden === 1 ? "value" : "values"}`;
  return event.model;
}

/** Reads the running gateway's log. The key stays in this tab. */
function Activity() {
  const [url, setUrl] = useState("http://localhost:8787");
  const [key, setKey] = useState("");
  const [open, setOpen] = useState<{ url: string; key: string } | null>(null);
  const [events, setEvents] = useState<Event[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    let timer = 0;
    let stale = false;
    const load = async () => {
      try {
        const found = await readActivity(open.url, open.key);
        if (stale) return;
        setEvents(found.filter((event) => event.action !== "allow" || event.tools?.length));
        setError("");
      } catch (problem) {
        if (stale) return;
        setError((problem as Error).message);
      }
      timer = window.setTimeout(load, 3000);
    };
    load();
    return () => { stale = true; clearTimeout(timer); };
  }, [open]);

  return (
    <section className="mt-10">
      <h2 className="text-[17px] leading-6 font-semibold">Activity</h2>
      <p className="mt-0.5 mb-3 text-soft">See what your agents are doing. No message text is ever stored.</p>
      {!events && <form className="flex flex-wrap gap-2" onSubmit={(e: FormEvent) => { e.preventDefault(); setError(""); setOpen({ url, key: key.trim() }); }}>
        <input className="field min-w-0 grow basis-44" value={url} onChange={(e) => setUrl(e.target.value)} aria-label="Gateway address" spellCheck={false} />
        <input className="field min-w-0 grow basis-44" type="password" value={key} onChange={(e) => setKey(e.target.value)} placeholder="Your Kavach key" aria-label="Kavach key" autoComplete="off" />
        <Button type="submit" icon={Eye}>Show</Button>
      </form>}
      {error && <p role="alert" className="mt-2 text-stop">{error}</p>}
      {events && !events.length && <p className="rounded-[14px] bg-wash px-5 py-8 text-center text-soft">Connected. Nothing to show yet.</p>}
      {events && events.length > 0 && <ul className="card overflow-hidden" aria-live="polite">{events.map((event) => {
        const [name, tone] = OUTCOMES[event.action] ?? [event.action, "idle"];
        return <li key={event.previous} className="grid animate-step grid-cols-[76px_minmax(0,1fr)_auto] items-center gap-3 border-line px-5 py-3 not-first:border-t"><span><Tag tone={tone}>{name}</Tag></span><span className="truncate" title={what(event)}>{what(event)}</span><span className="text-[13px] text-soft">{event.key || AGENTS[event.agent] || "Agent"}, {new Date(event.time).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</span></li>;
      })}</ul>}
    </section>
  );
}

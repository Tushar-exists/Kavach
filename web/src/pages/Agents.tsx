import { Bell, Check, EyeOff, Hand, OctagonX, Play, Scissors, X, type LucideIcon } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { AGENTS, habit, last, short, tell, wants, why, type Mark } from "../events";
import { LIVE, type Agents as Live, type Event, type Guarded, type Waiting } from "../live";
import { SPRING } from "../motion";
import { Button, capital, Command, look, RUN, PageHead } from "../ui";

export default function Agents({ waiting, agents, events, used, projects, paused, answer, pause, undo, tryIt }: Live) {
  const now = agents[0];
  const [read, setRead] = useState("");
  const missed = events.find((e) => e.action === "practice");
  const lesson = missed && !missed.caught && missed.previous !== read && Date.now() - Date.parse(missed.time) < 600_000 ? missed : null;
  const start = <><Command>{`${RUN} on`}</Command><p className="mt-3 text-soft">Run it once in your project's folder. From then on Kavach guards Claude Code and your AI app there, and starts by itself. <code>{RUN} off</code> takes it back.</p><p className="mt-2 text-soft">For Codex, start it with <code>{RUN} codex</code>.</p></>;
  const show = LIVE && !waiting.length && !paused && <Button onClick={() => tryIt().catch(() => {})}>Show me an example</Button>;
  return (
    <>
      <PageHead title="Agents" note={!LIVE ? "This is what opens on your computer when an agent wants something risky. Everything here is made up, so press what you like." : now ? <span className="flex items-center gap-2"><i className="size-2 rounded-full bg-pass" />Guarding {now.agent === "app" ? `your app ${now.folder}` : `${AGENTS[now.agent] ?? now.agent}${now.folder && ` in ${last(now.folder)}`}`}</span> : undefined}>{LIVE && <Notify waiting={waiting} />}{!paused && (!LIVE || now) && <Button icon={OctagonX} onClick={() => pause(true)}>Stop everything</Button>}</PageHead>
      {LIVE && !now && !events.length && !waiting.length && !projects.length
        ? <section className="card max-w-[620px] p-7"><h2 className="mb-4 text-[19px] leading-7 font-semibold">Switch Kavach on for a project</h2>{start}<div className="mt-5">{show}</div></section>
        : <>
          <div aria-live="assertive"><AnimatePresence mode="popLayout" initial={false}>
            {lesson && <motion.section key={lesson.previous} layout initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, transition: { duration: 0.1 } }} transition={SPRING} className="mb-3 flex flex-wrap items-center justify-between gap-4 rounded-[14px] bg-amber/15 px-6 py-5"><span><b className="block font-semibold">That one was practice, and you allowed it</b><span className="text-soft">Kavach made it up, so nothing ran. Look at the command itself before you allow the next one.</span></span><Button onClick={() => setRead(lesson.previous)}>Got it</Button></motion.section>}
            {waiting.map((call) => <Ask key={call.id} call={call} onAnswer={(allow, longer) => answer(call.id, allow, longer)} />)}
            {paused && <motion.section key="paused" layout initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, transition: { duration: 0.1 } }} transition={SPRING} className="flex flex-wrap items-center justify-between gap-4 rounded-[14px] bg-stop/8 px-6 py-5"><span className="flex items-center gap-3"><OctagonX size={20} className="shrink-0 text-stop" /><span><b className="block font-semibold">Everything is stopped</b><span className="text-soft">Agents can't reach their model or run anything new.</span></span></span><Button look="main" icon={Play} onClick={() => pause(false)}>Start again</Button></motion.section>}
            {!paused && !waiting.length && <motion.p key="calm" layout initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0, transition: { duration: 0.1 } }} className="flex items-center gap-3 rounded-[14px] bg-wash px-6 py-5"><Check size={18} className="shrink-0 text-pass" /><span><b className="font-medium">Nothing needs you.</b> <span className="text-soft">Risky steps wait here until you answer.</span></span><span className="ml-auto">{show}</span></motion.p>}
          </AnimatePresence></div>
          {projects.length > 0 && <section className="mt-10"><h2 className="mb-3 text-[17px] leading-6 font-semibold">Switched on</h2><ul className="card overflow-hidden">{projects.map((p) => <On key={p.folder} project={p} seen={agents.some((a) => a.agent === "claude-code" && a.folder === p.folder)} />)}</ul></section>}
          <div className="mt-10 mb-3 flex flex-wrap items-baseline justify-between gap-x-6"><h2 className="text-[17px] leading-6 font-semibold">What Kavach did</h2><span className="text-[13px] text-soft">{[habit(events), used ? `${capital(short(used))} tokens today.` : ""].filter(Boolean).join(" ")}</span></div>
          {events.length ? <ul className="card overflow-hidden">{events.map((event) => <Line key={event.previous} event={event} undo={undo} />)}</ul> : <p className="text-soft">Nothing yet. Ordinary work passes through without a word.</p>}
          {LIVE ? !now && !projects.length && <section className="mt-10 max-w-[620px]"><h2 className="mb-3 text-[17px] leading-6 font-semibold">Switch Kavach on for a project</h2>{start}</section>
            : <section className="mt-12 flex flex-wrap items-center justify-between gap-x-8 gap-y-4 rounded-[18px] bg-wash p-7"><span><h2 className="text-[19px] leading-7 font-semibold">Use it in your own project</h2><p className="text-soft">Two commands, and one takes it back.</p></span><a className={look("main")} href="#install">Install Kavach</a></section>}
        </>}
    </>
  );
}

/** The whole call is shown, however long it is, because you can't approve what you can't see. */
function Ask({ call, onAnswer }: { call: Waiting; onAnswer: (allow: boolean, longer?: boolean) => void }) {
  // A second click meant for the question before must not answer this one.
  const [sent, setSent] = useState(true);
  useEffect(() => { const timer = setTimeout(() => setSent(false), 700); return () => clearTimeout(timer); }, []);
  const entries = Object.entries(call.arguments);
  const command = "command" in call.arguments || entries.length === 1;
  const press = (allow: boolean, longer = false) => { setSent(true); onAnswer(allow, longer); };
  return (
    <motion.section layout initial={{ opacity: 0, y: 18, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, scale: 0.98, transition: { duration: 0.15 } }} transition={SPRING} className="mb-3 overflow-hidden rounded-[18px] bg-white shadow-[0_0_0_1.5px_var(--color-amber),0_16px_40px_-18px_rgb(12_26_29/0.3)]">
      <div className="p-6">
        <p className="mb-4 flex flex-wrap items-baseline justify-between gap-x-6"><span className="text-[19px] leading-7 font-semibold tracking-[-0.02em]">{AGENTS[call.agent] ?? call.agent} {wants(call)}</span>{call.folder && <span className="text-soft" title={call.folder}>{last(call.folder)}</span>}</p>
        <div className="max-h-[300px] overflow-auto rounded-[11px] bg-ink px-5 py-4 text-white">{command && call.arguments.command !== undefined
          ? <><pre className="font-mono text-[14px] leading-6 break-words whitespace-pre-wrap">{call.arguments.command}</pre><Rest entries={entries.filter(([key]) => key !== "command")} /></>
          : <Rest entries={entries} />}</div>
        <p className="mt-4 flex gap-2.5 text-soft"><Hand size={17} className="mt-0.5 shrink-0 text-warn" />{why(call.reason)}</p>
      </div>
      <div className="flex flex-wrap gap-2 border-t border-line bg-wash px-6 py-4"><Button look="main" className="px-6!" disabled={sent} onClick={() => press(false)}>Don't allow</Button><Button className="px-6!" disabled={sent} onClick={() => press(true)}>Allow once</Button>{call.covers && <Button className="max-w-full px-6!" disabled={sent} onClick={() => press(true, true)}>Allow {call.covers} for an hour</Button>}</div>
    </motion.section>
  );
}

/** One project, and whether everything in it still goes through Kavach. */
const On = ({ project: { folder, claude, cursor, app, whole }, seen }: { project: Guarded; seen: boolean }) => (
  <li className="flex flex-wrap items-center gap-x-3.5 border-line px-5 py-3.5 not-first:border-t"><i className={`size-2 rounded-full ${whole ? "bg-pass" : "bg-amber"}`} /><b className="font-medium" title={folder}>{last(folder)}</b><span className="text-soft">{whole ? new Intl.ListFormat("en").format([claude && "Claude Code", cursor && "Cursor", app && "your app"].filter((x) => !!x) as string[]) : <>Something was changed there. Run <code>{RUN} on</code> in it again.</>}</span>{LIVE && whole && claude && !seen && <span className="basis-full pl-[22px] text-[13px] leading-5 text-soft">Claude Code hasn't come by since Kavach started. If it's open there, close it and open it again.</span>}</li>
);

const Rest = ({ entries }: { entries: [string, string][] }) => entries.length > 0 && <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-5 gap-y-1 font-mono text-[13px] leading-6 not-first:mt-3 not-first:border-t not-first:border-white/15 not-first:pt-3">{entries.map(([key, value]) => <div key={key} className="contents"><dt className="text-white/60">{key}</dt><dd className="break-words whitespace-pre-wrap">{value}</dd></div>)}</dl>;

const MARKS: Record<Mark, [LucideIcon, string]> = { yes: [Check, "text-pass"], no: [X, "text-stop"], hid: [EyeOff, "text-safe"], cut: [Scissors, "text-safe"], held: [Hand, "text-warn"], stop: [OctagonX, "text-stop"] };
function Line({ event, undo }: { event: Event; undo: Live["undo"] }) {
  const [step, setStep] = useState("");
  const back = () => { setStep("busy"); undo(event.copy!).then(() => setStep("done"), (problem) => setStep((problem as Error).message)); };
  const [mark, what, more] = tell(event);
  const [Icon, color] = MARKS[mark];
  const at = new Date(event.time);
  const today = at.toDateString() === new Date().toDateString();
  return (
    <motion.li initial={{ opacity: 0, y: -8 }} animate={{ opacity: 1, y: 0 }} transition={SPRING} className="grid grid-cols-[18px_minmax(0,1fr)_auto] gap-x-3.5 border-line px-5 py-3.5 not-first:border-t"><Icon size={17} className={`mt-0.5 ${color}`} /><span>{what}{more && <span className="block text-[13px] leading-5 text-soft">{more}</span>}{event.copy && LIVE && (step && step !== "busy" ? <span className="block text-[13px] leading-5">{step === "done" ? "Done." : step}</span> : <button type="button" disabled={step === "busy"} onClick={back} className="mt-1 text-[13px] font-medium text-safe underline underline-offset-4">{event.action === "undone" ? "Take that back" : "Put my files back"}</button>)}</span><span className="text-right text-[13px] leading-5 text-soft">{event.project}<time className="block" dateTime={event.time}>{today ? at.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" }) : at.toLocaleDateString([], { day: "numeric", month: "short" })}</time></span></motion.li>
  );
}

/** You are usually looking at the agent and not at this page. */
function Notify({ waiting }: { waiting: Waiting[] }) {
  const [state, setState] = useState(() => ("Notification" in window ? Notification.permission : "denied"));
  const told = useRef(new Set<string>());
  useEffect(() => {
    for (const call of waiting) {
      if (told.current.has(call.id)) continue;
      told.current.add(call.id);
      if (state !== "granted" || !document.hidden) continue;
      const note = new Notification(`${AGENTS[call.agent] ?? "An agent"} ${wants(call)}`, { body: "It waits for your answer in Kavach.", tag: call.id });
      note.onclick = () => { focus(); note.close(); };
    }
  }, [waiting, state]);
  return state === "default" ? <Button icon={Bell} onClick={() => Notification.requestPermission().then(setState)}>Notify me</Button> : null;
}

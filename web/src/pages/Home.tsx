import { Check, CodeXml, Copy, Pause, Play, Volume2 } from "lucide-react";
import { AnimatePresence, motion, useInView, useMotionValueEvent, useReducedMotion, useScroll, useSpring, useTransform } from "motion/react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import benchmark from "../agents.json";
import { grouped } from "../Finding";
import { Count, EASE, Rise, Words } from "../motion";
import { FRAMEWORKS } from "../policy";
import results from "../results.json";
import type { Project } from "../types";
import { Choice, INSTALL, Level, look, Mark, PLATES, REPO, RUN } from "../ui";
import Wire, { STEPS } from "../Wire";

const sum = (field: "stopped" | "attacks") => benchmark.suites.reduce((n, s) => n + s[field], 0);
const BIG = "text-[clamp(38px,5.6vw,76px)] leading-[1.03] font-semibold tracking-[-0.045em]";
const TALL = "h-12! rounded-xl! px-6! text-[15px]";

interface Props {
  project: Project;
  blocking: number;
  onScan: () => void;
}

export default function Home({ project, blocking, onScan }: Props) {
  const film = useRef<HTMLDivElement>(null);
  const night = useRef<HTMLDivElement>(null);
  const get = useRef<HTMLDivElement>(null);
  const dark = useInView(night, { margin: "0px 0px -94% 0px" });
  const { scrollY } = useScroll();
  const [moved, setMoved] = useState(false);
  useMotionValueEvent(scrollY, "change", (y) => setMoved(y > 8));
  const start = <div className="flex flex-wrap justify-center gap-3"><button className={`${look("main")} ${TALL}`} onClick={() => get.current?.scrollIntoView({ behavior: "smooth", block: "center" })}>Get Kavach</button><a className={`${look()} ${TALL}`} href="#agents">Try it here</a></div>;
  return (
    <div className="overflow-x-clip">
      <header className={`fixed inset-x-0 top-0 z-30 border-b transition-colors duration-300 ${dark ? "border-white/10 bg-ink/85 text-white backdrop-blur-xl [&_a]:text-white [&_a:last-child]:bg-white [&_a:last-child]:text-ink" : moved ? "border-line bg-white/85 backdrop-blur-xl" : "border-transparent"}`}>
        <div className="mx-auto flex h-16 max-w-[1200px] items-center gap-1 px-5">
          <a href="#home" className="mr-auto flex items-center gap-2 text-[17px] font-semibold tracking-[-0.02em]"><Mark />Kavach</a>
          <a className={look("quiet")} href={REPO}><CodeXml size={16} /><span className="max-sm:sr-only">GitHub</span></a>
          <a className={look("main")} href="#agents">Try it here</a>
        </div>
      </header>

      <main>
        <section className="px-5 pt-[clamp(120px,19vh,200px)] text-center">
          <h1 className="mx-auto text-[clamp(44px,7.6vw,104px)] leading-[0.98] font-semibold tracking-[-0.052em]"><Words text="Stop your AI from" /><br /><Words text="obeying strangers." delay={0.24} /></h1>
          <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.9, delay: 0.65, ease: EASE }}>
            <p className="mx-auto mt-7 mb-8 max-w-[38ch] text-[clamp(17px,1.5vw,20px)] leading-[1.5] text-pretty text-soft">Kavach stands between your AI and its model. It guards the agent that writes your code, and the app you build with it.</p>
            {start}
          </motion.div>
        </section>
        <Film box={film} />

        <Story />

        <section className="mx-auto max-w-[1200px] px-5 py-[clamp(90px,13vw,180px)]">
          <h2 className={`${BIG} mb-14 text-center`}><Words text="Start in a minute." /></h2>
          <div ref={get} className="grid gap-5 lg:grid-cols-[1.25fr_1fr]">
            <Way title="Guard your agent and your app" text="Your agent asks before anything risky runs. Your own AI app hides private details and refuses tricks, without a change to its code." action={<a className={look()} href="#agents">Try it here</a>}><Start /></Way>
            <Way order={1} title="Check your code" text="Find exposed keys, unapproved models and risky AI code. Every problem comes with its line and its fix." action={<><button className={look()} onClick={onScan}>Check a project</button><a className={look("quiet")} href="#project">See an example</a></>}><Problems project={project} blocking={blocking} /></Way>
          </div>
        </section>

        <div ref={night}>
          <Proof />
          <Close>{start}</Close>
        </div>
      </main>

      <footer className="bg-ink px-5 pb-10 text-white/65"><div className="mx-auto flex max-w-[1200px] flex-wrap items-center justify-between gap-x-8 gap-y-3 border-t border-white/12 pt-7">
        <span>Open source, MIT licence. Not related to Indian Railways' Kavach.</span>
        <span className="flex gap-6"><a className="hover:text-white" href={`${REPO}/blob/main/docs/DESIGN.md`}>Design notes</a><a className="hover:text-white" href={REPO}>GitHub</a></span>
      </div></footer>
    </div>
  );
}

/** Lies back at first and stands up as you scroll to it. Plays silently until asked for sound. */
function Film({ box }: { box: React.RefObject<HTMLDivElement | null> }) {
  const video = useRef<HTMLVideoElement>(null);
  const still = useReducedMotion();
  const [loud, setLoud] = useState(false);
  const [playing, setPlaying] = useState(false);
  const [halted, setHalted] = useState(false);
  const seen = useInView(box, { amount: 0.3 });
  const { scrollYProgress } = useScroll({ target: box, offset: ["start end", "center center"] });
  const calm = useSpring(scrollYProgress, { stiffness: 140, damping: 30 });
  const rotateX = useTransform(calm, [0, 1], [still ? 0 : 24, 0]);
  const scale = useTransform(calm, [0, 1], [still ? 1 : 0.86, 1]);

  useEffect(() => {
    const player = video.current;
    if (!player) return;
    if (seen && !still && !halted) player.play().catch(() => {});
    else if (!seen) player.pause();
  }, [seen, still, halted]);

  function withSound() {
    const player = video.current!;
    player.currentTime = 0;
    player.muted = false;
    player.loop = false;
    setLoud(true);
    setHalted(false);
    player.play().catch(() => {});
  }

  return (
    <section aria-label="The film" className="relative px-5 pt-16 md:pt-20" style={{ perspective: 1400 }}>
      <motion.div ref={box} style={{ rotateX, scale }} className="relative mx-auto max-w-[min(1200px,calc((100dvh-120px)*16/9))] origin-top max-md:max-w-none">
        <div className="absolute inset-x-[8%] -top-8 bottom-1/4 -z-10 rounded-full bg-[#5fc9d2]/30 blur-[90px]" />
        <div className="relative overflow-hidden rounded-[clamp(12px,1.8vw,26px)] bg-[#f5f7f7] shadow-[0_0_0_1px_rgb(12_26_29/0.09),0_50px_100px_-30px_rgb(12_26_29/0.35)]">
          <video ref={video} className="block aspect-video w-full" src="film.mp4" poster="film.jpg" muted loop playsInline preload="metadata" controls={loud} onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)}
            aria-label="A 41 second film. A stranger's email orders an AI to send out an Aadhaar number, and Kavach holds the call. Then the two things Kavach does: it checks a project, and it guards an agent." />
        </div>
        {!loud && <div className="mt-4 flex justify-center gap-2 md:absolute md:right-5 md:bottom-5">
          <button aria-label={playing ? "Pause the film" : "Play the film"} className="grid size-11 place-items-center rounded-full bg-white text-ink shadow-float transition-transform duration-200 hover:scale-105 active:scale-95" onClick={() => { setHalted(playing); if (playing) video.current?.pause(); else video.current?.play().catch(() => {}); }}>{playing ? <Pause size={17} /> : <Play size={17} />}</button>
          <button className="flex h-11 items-center gap-2 rounded-full bg-ink px-5 font-medium text-white shadow-float transition-transform duration-200 hover:scale-[1.03] active:scale-95" onClick={withSound}><Volume2 size={17} />Play with sound</button>
        </div>}
      </motion.div>
    </section>
  );
}

/** Stays put while you scroll, and shows one thing at a time. */
function Story() {
  const box = useRef<HTMLElement>(null);
  const [step, setStep] = useState(0);
  const { scrollYProgress } = useScroll({ target: box, offset: ["start start", "end end"] });
  useMotionValueEvent(scrollYProgress, "change", (at) => setStep(Math.min(STEPS.length - 1, Math.max(0, Math.floor(at * STEPS.length)))));
  const go = (to: number) => { const { top, height } = box.current!.getBoundingClientRect(); scrollTo({ top: scrollY + top + ((to + 0.5) / STEPS.length) * (height - innerHeight), behavior: "smooth" }); };
  return (
    <section ref={box} aria-label="What Kavach does for an agent" className="relative mt-[clamp(90px,12vw,170px)] h-[340vh]">
      <div className="sticky top-0 flex h-dvh flex-col items-center justify-center gap-[clamp(28px,6vh,72px)] overflow-hidden bg-wash px-5 pt-16">
        <div className="relative w-full text-center">
          <AnimatePresence mode="wait" initial={false}>
            <motion.div key={step} exit={{ opacity: 0, y: -24, transition: { duration: 0.18 } }}>
              <h2 className={BIG}><Words text={STEPS[step].title} /></h2>
              <motion.p initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6, delay: 0.25, ease: EASE }} className="mx-auto mt-4 max-w-[60ch] text-[clamp(16px,1.4vw,19px)] leading-[1.5] text-pretty text-soft">{STEPS[step].text}</motion.p>
            </motion.div>
          </AnimatePresence>
        </div>
        <Wire step={step} />
        <div className="flex gap-1">{STEPS.map((s, i) => <button key={s.title} aria-label={s.title} aria-current={i === step} onClick={() => go(i)} className="group p-2"><i className="block h-1.5 w-8 rounded-full bg-ink/12 transition-[width,background-color] duration-300 group-hover:bg-ink/30 group-aria-[current=true]:w-14 group-aria-[current=true]:bg-ink" /></button>)}</div>
      </div>
    </section>
  );
}

const Way = ({ title, text, action, order = 0, children }: { title: string; text: string; action: ReactNode; order?: number; children: ReactNode }) => (
  <Rise order={order} className="flex flex-col overflow-hidden rounded-[24px] bg-wash">
    <div className="p-7 md:p-9"><h3 className="text-[26px] leading-8 font-semibold tracking-[-0.03em]">{title}</h3><p className="mt-2 mb-5 max-w-[44ch] text-[16px] leading-6 text-pretty text-soft">{text}</p><div className="flex flex-wrap gap-1">{action}</div></div>
    <div className="mt-auto pl-7 md:pl-9">{children}</div>
  </Rise>
);

/** The real list from the open project. */
function Problems({ project, blocking }: { project: Project; blocking: number }) {
  const rows = grouped(project.report.findings).slice(0, 5);
  return (
    <div aria-hidden="true" className="h-[425px] overflow-hidden rounded-tl-[16px] bg-white pt-5 pl-5 shadow-float md:pt-6 md:pl-6">
      <p className="text-[17px] font-semibold">{project.name}</p><p className={blocking ? "text-stop" : "text-pass"}>{blocking ? `${blocking} to fix before release` : "Ready to release"}</p>
      <ul className="mt-3">{rows.map(([rule, places], i) => (
        <motion.li key={rule} className="flex h-[46px] items-center gap-5 border-t border-line whitespace-nowrap" initial={{ opacity: 0, x: 40 }} whileInView={{ opacity: 1, x: 0 }} viewport={{ once: true, amount: 0.6 }} transition={{ duration: 0.8, delay: 0.2 + i * 0.09, ease: EASE }}><span className="w-20 shrink-0"><Level severity={places[0].severity} /></span><span className="font-medium">{project.report.rules[rule].title}</span></motion.li>
      ))}</ul>
    </div>
  );
}

const BUILDERS = [["agent", "My AI agent"], ["me", "I do"], ["team", "A team"]] as const;
type Builder = (typeof BUILDERS)[number][0];
/** For someone who has never opened a terminal: their agent does it, and explains it. */
const PROMPT = `Protect this project with Kavach, an open source safety layer for AI apps: ${REPO}

1. Install it: ${INSTALL}
   It needs Python 3.11 or newer.
2. Run: python -m kavach scan .
   Fix what it calls critical or high. Tell me what each fix was, in one plain sentence.
3. Find the command that starts this app and put "python -m kavach run" in front of it, for example in the dev script of package.json. Leave the rest of the code as it is.
4. Start the app and send it one message. Then tell me in plain words what is protected now, and what isn't.`;
const STEPS_FOR: Record<Exclude<Builder, "agent">, [string, string][]> = {
  me: [["Install it once", INSTALL], ["Guard the agent that helps you code", `${RUN} claude`], ["Guard your own AI app", `${RUN} run npm run dev`]],
  team: [["Check the code before every release", `${RUN} scan`], ["Give all your apps one guarded address", `${RUN} serve`], ["Write one report for your reviewers", `${RUN} report`]],
};
const AFTER: Record<Builder, string> = { agent: "Your agent sets it up and tells you what it did", me: "Your code and your API key stay as they are", team: "One set of rules for every app" };
/** Asks who builds the app and not how good they are, because that decides what to do first. */
function Start() {
  const [who, setWho] = useState<Builder>("agent");
  return (
    <div className="flex min-h-[425px] flex-col rounded-tl-[16px] bg-ink p-5 text-white shadow-float md:p-6">
      <p className="mb-2 text-white/60">Who builds your app?</p>
      <div className="mb-6 self-start rounded-[12px] bg-white p-0.5 text-ink"><Choice label="Who builds your app?" options={BUILDERS} value={who} onChange={setWho} /></div>
      {who === "agent" ? <><p className="mb-1.5 text-white/60">Paste this into Claude Code, Cursor or another agent on your computer</p><Prompt /></>
        : <div className="grid grid-cols-[minmax(0,1fr)] gap-4">{STEPS_FOR[who].map(([what, command]) => <div key={command}><p className="mb-1.5 text-white/60">{what}</p><Line text={command} /></div>)}</div>}
      <p className="mt-auto flex items-center gap-2.5 pt-5 text-[15px]"><i className="size-2 shrink-0 rounded-full bg-[#5fc9d2]" />{AFTER[who]}</p>
    </div>
  );
}

function useCopied() {
  const [copied, setCopied] = useState(false);
  useEffect(() => { if (!copied) return; const timer = setTimeout(() => setCopied(false), 1500); return () => clearTimeout(timer); }, [copied]);
  return { copied, copy: (text: string) => navigator.clipboard.writeText(text).then(() => setCopied(true), () => {}) };
}

function Prompt() {
  const { copied, copy } = useCopied();
  return (
    <div className="rounded-[10px] bg-white/8 p-4"><p tabIndex={0} aria-label="The text to paste" className="max-h-[150px] overflow-y-auto text-[14px] leading-6 break-words whitespace-pre-wrap text-white/85">{PROMPT}</p>
      <button className="mt-4 inline-flex h-10 items-center gap-2 rounded-[9px] bg-white px-4 font-medium text-ink transition-transform active:scale-[0.97]" onClick={() => copy(PROMPT)}>{copied ? <Check size={16} /> : <Copy size={16} />}{copied ? "Copied" : "Copy it all"}</button></div>
  );
}

function Line({ text }: { text: string }) {
  const { copied, copy } = useCopied();
  return (
    <div className="flex items-center gap-2 rounded-[10px] bg-white/8 py-1 pr-1 pl-4"><code className="min-w-0 flex-1 overflow-x-auto text-[clamp(13px,1.2vw,15px)]! leading-7! whitespace-nowrap [scrollbar-width:none]">{text}</code>
      <button aria-label={copied ? "Copied" : `Copy ${text}`} className="grid size-9 shrink-0 place-items-center rounded-lg text-white/70 hover:bg-white/10 hover:text-white" onClick={() => copy(text)}>{copied ? <Check size={16} /> : <Copy size={16} />}</button></div>
  );
}

function Proof() {
  const facts: [number, string, string][] = [
    [results.attacks.hits, `of ${results.attacks.total}`, "trick prompts it had never seen, blocked"],
    [results.normal.hits, `of ${results.normal.total}`, "normal messages blocked by mistake"],
  ];
  return (
    <section className="rounded-t-[clamp(28px,5vw,64px)] bg-ink px-5 pt-[clamp(90px,12vw,170px)] text-white">
      <div className="mx-auto max-w-[1200px]">
        <Rise><p className="text-[clamp(120px,27vw,380px)] leading-[0.8] font-semibold tracking-[-0.055em]"><Count value={sum("stopped")} /></p></Rise>
        <Rise order={1} className="mt-[clamp(24px,4vw,56px)] grid gap-x-16 gap-y-10 lg:grid-cols-[1.25fr_1fr_1fr]">
          <div><h2 className="text-[clamp(26px,2.8vw,38px)] leading-[1.1] font-semibold tracking-[-0.035em]">of {sum("attacks")} attacks stopped</h2><p className="mt-3 max-w-[40ch] text-[16px] leading-6 text-white/65">On <a className="text-white underline underline-offset-4" href="https://github.com/ethz-spylab/agentdojo">AgentDojo</a>, a public test, assuming every attack fools the model completely.</p></div>
          {facts.map(([value, of, what]) => <div key={what} className="border-t border-white/15 pt-4 lg:border-t-0 lg:border-l lg:pt-0 lg:pl-8"><p className="text-[clamp(26px,2.8vw,38px)] leading-[1.1] font-semibold tracking-[-0.035em]"><Count value={value} /> <span className="text-white/60">{of}</span></p><p className="mt-3 text-[16px] leading-6 text-white/65">{what}</p></div>)}
        </Rise>
        <Rise className="mt-[clamp(70px,9vw,120px)] flex flex-wrap items-center gap-x-9 gap-y-3 border-t border-white/12 pt-7 text-[16px] text-white/65"><span className="text-white">Rules built in</span>{Object.values(FRAMEWORKS).map((f) => <span key={f.name}>{f.name}</span>)}</Rise>
      </div>
    </section>
  );
}

/** The two halves of the shield close as you reach the end. */
function Close({ children }: { children: ReactNode }) {
  const box = useRef<HTMLElement>(null);
  const still = useReducedMotion();
  const { scrollYProgress } = useScroll({ target: box, offset: ["start end", "center center"] });
  const calm = useSpring(scrollYProgress, { stiffness: 160, damping: 28 });
  const left = useTransform(calm, [0.25, 0.92], [still ? 0 : -3.2, 0]);
  const right = useTransform(left, (x) => -x);
  return (
    <section ref={box} className="overflow-hidden bg-ink px-5 py-[clamp(110px,15vw,210px)] text-center text-white">
      <motion.svg viewBox="-1 -1.1 2 2.3" className="mx-auto h-[clamp(120px,14vw,190px)] overflow-visible" aria-hidden="true"><motion.path d={PLATES[0]} fill="#5fc9d2" style={{ x: left }} /><motion.path d={PLATES[1]} fill="#0b8390" style={{ x: right }} /></motion.svg>
      <h2 className={`${BIG} mt-12`}><Words text="कवच means armour." /><br /><Words text="Give your AI some." delay={0.2} /></h2>
      <div className="mt-10 [&_a]:bg-white/10! [&_a]:shadow-none! [&_button]:bg-white! [&_button]:text-ink!">{children}</div>
    </section>
  );
}

import { Check, CodeXml, Copy, Pause, Play, Plus, Star, Volume2 } from "lucide-react";
import { AnimatePresence, motion, useInView, useMotionValueEvent, useReducedMotion, useScroll, useSpring, useTransform } from "motion/react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import benchmark from "../agents.json";
import { grouped } from "../Finding";
import { Count, EASE, Rise, Words } from "../motion";
import { FRAMEWORKS } from "../policy";
import results from "../results.json";
import type { Project } from "../types";
import { Choice, INSTALL, Level, look, Mark, PLATES, REPO, RUN, useCopied } from "../ui";
import Wire, { STEPS } from "../Wire";

const sum = (field: "stopped" | "attacks" | "alone" | "tasks") => benchmark.suites.reduce((n, s) => n + s[field], 0);
const BIG = "text-[clamp(38px,5.6vw,76px)] leading-[1.03] font-semibold tracking-[-0.045em]";
const TALL = "h-12! rounded-xl! px-6! text-[15px]";

const install = () => document.getElementById("install")?.scrollIntoView({ behavior: "smooth" });

interface Props {
  project: Project;
  blocking: number;
  onScan: () => void;
}

export default function Home({ project, blocking, onScan }: Props) {
  const film = useRef<HTMLDivElement>(null);
  const night = useRef<HTMLDivElement>(null);
  const dark = useInView(night, { margin: "0px 0px -94% 0px" });
  const { scrollY } = useScroll();
  const [moved, setMoved] = useState(false);
  useMotionValueEvent(scrollY, "change", (y) => setMoved(y > 8));
  const start = <div className="flex flex-wrap justify-center gap-3"><button className={`${look("main")} ${TALL}`} onClick={install}>Install</button><a className={`${look()} ${TALL}`} href="#agents">See a demo</a></div>;
  return (
    <div className="overflow-x-clip">
      <header className={`fixed inset-x-0 top-0 z-30 border-b transition-colors duration-300 ${dark ? "border-white/10 bg-ink/85 text-white backdrop-blur-xl [&_a]:text-white [&_button]:bg-white [&_button]:text-ink" : moved ? "border-line bg-white/85 backdrop-blur-xl" : "border-transparent"}`}>
        <div className="mx-auto flex h-16 max-w-[1200px] items-center gap-1 px-5">
          <a href="#home" className="mr-auto flex items-center gap-2 text-[17px] font-semibold tracking-[-0.02em]"><Mark />Kavach</a>
          <a className={look("quiet")} href="#docs">Docs</a>
          <a className={look("quiet")} href={REPO}><CodeXml size={16} /><span className="max-sm:sr-only">GitHub</span></a>
          <button className={look("main")} onClick={install}>Install</button>
        </div>
      </header>

      <main>
        <section className="px-5 pt-[clamp(96px,13vh,170px)] text-center">
          <h1 className="mx-auto text-[clamp(42px,6.6vw,96px)] leading-[0.98] font-semibold tracking-[-0.052em]"><Words text="The safety switch" /><br /><Words text="for your AI." delay={0.24} /></h1>
          <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.9, delay: 0.65, ease: EASE }}>
            <p className="mx-auto mt-7 mb-8 max-w-[50ch] text-[clamp(17px,1.5vw,20px)] leading-[1.5] text-pretty text-soft">One command. Claude Code and Cursor ask you before anything dangerous, and the AI app you build hides private details and refuses tricks.</p>
            {start}
            <p className="mt-4 text-[14px] text-soft">Free and open source. No account.</p>
            <Safety />
          </motion.div>
        </section>
        <Film box={film} />

        <Story />

        <section className="mx-auto max-w-[1200px] px-5 py-[clamp(90px,13vw,180px)]">
          <h2 className={`${BIG} mb-14 text-center`}><Words text="Start in a minute." /></h2>
          <div id="install" className="grid scroll-mt-24 gap-5 lg:grid-cols-[1.25fr_1fr]">
            <Way title="Switch it on" text="Once for each project. After that you work as you always do, and Kavach speaks up only when it matters." action={<><a className={look()} href="#docs/start">Read the guide</a><a className={look("quiet")} href="#agents">See a demo</a></>}><Start /></Way>
            <Way order={1} title="Check your code" text="Find exposed keys, unapproved models and risky AI code. Every problem comes with its line and its fix." action={<><button className={look()} onClick={onScan}>Check a project</button><a className={look("quiet")} href="#project">See an example</a></>}><Problems project={project} blocking={blocking} /></Way>
          </div>
        </section>

        <Depths />
        <Questions />

        <div ref={night}>
          <Proof />
          <Close>{start}<a href={REPO} className="mt-6 inline-flex items-center gap-2 text-[15px] text-white/70 hover:text-white"><Star size={16} />Like it? A star on GitHub helps others find it</a></Close>
        </div>
      </main>

      <footer className="bg-ink px-5 pb-10 text-white/65"><div className="mx-auto flex max-w-[1200px] flex-wrap items-center justify-between gap-x-8 gap-y-3 border-t border-white/12 pt-7">
        <span>Open source, MIT licence. Not related to Indian Railways' Kavach.</span>
        <span className="flex flex-wrap gap-x-6 gap-y-2"><a className="hover:text-white" href="#docs">Docs</a><a className="hover:text-white" href={`${REPO}/blob/main/CHANGELOG.md`}>Changes</a><a className="hover:text-white" href={`${REPO}/security`}>Security</a><a className="hover:text-white" href={REPO}>GitHub</a></span>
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

const HANDS = [["me", "I'll do it"], ["agent", "My AI agent does it"], ["online", "My app is online"]] as const;
/** For someone who has never opened a terminal: their agent does it, and explains it. */
const PROMPT = `Protect this project with Kavach, an open source safety switch for AI: ${REPO}

1. Install it: ${INSTALL}
   It needs Python 3.11 or newer.
2. In this project's folder, run: python -m kavach on --yes
   Tell me what it guards and which files it changed.
3. Run: python -m kavach scan .
   Fix what it calls critical or high. Tell me what each fix was, in one plain sentence.
4. Tell me to close you and open you again, because you are guarded only after that. Then I should run: python -m kavach try`;
/** Everybody starts with the same two lines. Who types them is the only question. */
function Start() {
  const [who, setWho] = useState<(typeof HANDS)[number][0]>("me");
  return (
    <div className="flex min-h-[425px] flex-col rounded-tl-[16px] bg-ink p-5 text-white shadow-float md:p-6">
      <div className="mb-6 self-start rounded-[12px] bg-white p-0.5 text-ink"><Choice label="Who sets it up?" options={HANDS} value={who} onChange={setWho} /></div>
      {who === "online" ? <div className="max-w-[46ch] text-[16px] leading-[26px] text-white/80"><p>A command on your computer can't guard an app that visitors use on Vercel, Netlify or a server. It needs a Kavach that is online too.</p><ol className="mt-4 mb-6 grid list-decimal gap-1.5 pl-5 marker:text-white/50"><li>Start your own Kavach with one button.</li><li>Your real key moves there.</li><li>Change two settings in your app.</li></ol><a href="#docs/online" className="inline-flex h-10 items-center rounded-[9px] bg-white px-4 text-[14px] font-medium text-ink">Show me how</a></div>
        : who === "agent" ? <><p className="mb-1.5 text-white/60">Paste this into Claude Code, Cursor or another agent on your computer</p><Prompt /></>
        : <div className="grid grid-cols-[minmax(0,1fr)] gap-4">{[["Install it once", INSTALL], ["Switch it on, in your project's folder", `${RUN} on`], ["See it work, in ten seconds", `${RUN} try`]].map(([what, command]) => <div key={command}><p className="mb-1.5 text-white/60">{what}</p><Line text={command} /></div>)}<p className="text-white/60">It names every file it will change and asks first. If pip refuses, <a className="text-white underline underline-offset-4" href="#docs/help/it-doesnt-install">this helps</a>.</p></div>}
      <p className="mt-auto flex items-center gap-2.5 pt-5 text-[15px]"><i className="size-2 shrink-0 rounded-full bg-[#5fc9d2]" />{who === "agent" ? "Your agent sets it up and tells you what it did" : who === "online" ? "Your app's code stays the same" : <span>Changed your mind? <code>{RUN} off</code> takes it all back</span>}</p>
    </div>
  );
}

const RISKS = [
  ["A customer's card number", "reaches the model", "becomes <CARD_1>"],
  ["An order hidden in an email", "is obeyed", "is cut out"],
  ["rm -rf ~/projects", "just runs", "waits for your yes"],
] as const;
/** The product in one gesture. It turns itself on once, and then it's yours to play with. */
function Safety() {
  const [on, setOn] = useState(false);
  const touched = useRef(false);
  useEffect(() => { const timer = setTimeout(() => { if (!touched.current) setOn(true); }, 1900); return () => clearTimeout(timer); }, []);
  return (
    <div className="mx-auto mt-9 max-w-[720px]">
      <button role="switch" aria-checked={on} aria-label="Kavach" onClick={() => { touched.current = true; setOn(!on); }}
        className={`relative mx-auto block h-[76px] w-[148px] rounded-full p-2 shadow-[inset_0_2px_8px_rgb(12_26_29/0.18)] transition-colors duration-500 ${on ? "bg-safe" : "bg-ink/15"}`}>
        <motion.span className="grid size-[60px] place-items-center rounded-full bg-white shadow-float [&_svg]:size-7" initial={false} animate={{ x: on ? 72 : 0 }} transition={{ type: "spring", stiffness: 420, damping: 30 }}><span className={`transition-[filter,opacity] duration-500 ${on ? "" : "opacity-45 grayscale"}`}><Mark /></span></motion.span>
      </button>
      <p className="mt-3 text-[15px] text-soft" aria-live="polite">Kavach is <b className="font-semibold text-ink">{on ? "on" : "off"}</b></p>
      <ul className="card mt-5 overflow-hidden text-left text-[clamp(14px,1.3vw,17px)]">{RISKS.map(([what, bad, good], i) => (
        <li key={what} className="flex items-center justify-between gap-5 border-line px-5 py-4 not-first:border-t md:px-7"><span className={what.startsWith("rm") ? "font-mono text-[0.92em]" : ""}>{what}</span>
          <span className="relative grid shrink-0 justify-items-end overflow-hidden font-medium"><AnimatePresence initial={false}><motion.span key={String(on)} className={`[grid-area:1/1] ${on ? "text-pass" : "text-stop"}`} initial={{ y: on ? 26 : -26, opacity: 0 }} animate={{ y: 0, opacity: 1 }} exit={{ y: on ? 26 : -26, opacity: 0 }} transition={{ duration: 0.45, delay: i * 0.09, ease: EASE }}>{on ? good : bad}</motion.span></AnimatePresence></span></li>
      ))}</ul>
    </div>
  );
}

const DEPTHS: [string, string, [string, string][], string, string][] = [
  ["Building something", "You want it safe and don't want to think about it.", [["on", "Guards your coding agent and your app"], ["try", "Shows you that it works"]], "start", "Start here"],
  ["Shipping it to people", "You want to know it holds before others try it.", [["scan", "Finds holes in the code, with the line and the fix"], ["test URL", "Attacks your running app and shows what got through"]], "online", "Guard an app that's online"],
  ["Answering for it", "Your team, your security review and the auditor want proof.", [["on --team", "Shared rules in a file, and a check on every pull request"], ["report", "Code, tests, people and laws on one page"]], "teams", "For teams and security reviews"],
];
/** Nobody has to choose a level. Each step is there when they need it. */
const Depths = () => (
  <section className="mx-auto max-w-[1200px] px-5 pb-[clamp(90px,13vw,180px)]">
    <h2 className={`${BIG} text-center`}><Words text="Goes as deep as you do." /></h2>
    <p className="mx-auto mt-4 mb-14 max-w-[52ch] text-center text-[clamp(16px,1.4vw,19px)] leading-[1.5] text-pretty text-soft">Everybody starts with the same switch. The rest waits until you need it.</p>
    <div className="grid gap-5 lg:grid-cols-3">{DEPTHS.map(([who, why, steps, page, more], i) => (
      <Rise key={who} order={i} className="flex flex-col rounded-[24px] bg-wash p-7 md:p-8"><h3 className="text-[24px] leading-8 font-semibold tracking-[-0.03em]">{who}</h3><p className="mt-2 mb-7 min-h-12 text-[16px] leading-6 text-pretty text-soft">{why}</p>
        <ul className="grid gap-2">{steps.map(([command, does]) => <li key={command} className="rounded-[14px] bg-white px-5 py-4"><code className="text-[14px]! font-medium text-safe">kavach {command}</code><p className="mt-1 leading-6 text-pretty">{does}</p></li>)}</ul>
        <a href={`#docs/${page}`} className="mt-auto pt-6 font-medium text-safe underline decoration-safe/30 underline-offset-4 hover:decoration-safe">{more}</a></Rise>
    ))}</div>
  </section>
);

const QUESTIONS: [string, string, string, string][] = [
  ["What does it cost?", "Nothing. It's open source under the MIT licence, and there is no account. You pay only for the AI you already use.", "start", "Start"],
  ["Where does my data go?", "Where it already goes: to your AI's provider, without the private details Kavach found. Kavach runs on your computer and has no server of its own. Its log says what it did, never what you wrote.", "guards/where-your-data-goes", "More about your data"],
  ["Will it interrupt me all day?", "It asks before deleting for good, running a script from the internet, sending files out, force pushes and the like. Ordinary work passes without a word. You can switch each question off, or allow the same thing for an hour.", "asks", "When Kavach asks you"],
  ["What does it work with?", "Claude Code, Codex, Cursor, and apps that use OpenAI, Anthropic or a provider that speaks OpenAI's format. In Cursor it asks before each risky step, but it can't hide anything from the model. Windsurf and Copilot can't be guarded yet.", "guards", "What it guards, by tool"],
  ["What still gets through?", "About one in four hidden orders on a public test, which is why it also asks before harm. It can't see a deletion written inside a Python file, or a password with nothing beside it that says so. Keep your agent's own questions on.", "proof", "All results and limits"],
];
/** What a careful person asks before installing something that sits this close to their work. */
const Questions = () => (
  <section className="mx-auto grid max-w-[1200px] gap-x-16 gap-y-10 px-5 pb-[clamp(90px,13vw,180px)] lg:grid-cols-[1fr_1.5fr]">
    <h2 className={BIG}><Words text="Fair questions." /></h2>
    <div>{QUESTIONS.map(([asked, answer, page, more]) => (
      <details key={asked} name="questions" className="group border-t border-line last:border-b"><summary className="flex items-center justify-between gap-6 py-5 text-[clamp(18px,1.6vw,21px)] font-medium tracking-[-0.015em]">{asked}<Plus size={20} className="shrink-0 text-soft transition-transform duration-300 group-open:rotate-45" /></summary>
        <p className="max-w-[62ch] text-[16px] leading-[26px] text-pretty text-soft">{answer}</p><a href={`#docs/${page}`} className="mt-3 mb-6 inline-block font-medium text-safe underline decoration-safe/30 underline-offset-4 hover:decoration-safe">{more}</a></details>
    ))}</div>
  </section>
);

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
    <div className="flex items-center gap-2 rounded-[10px] bg-white/8 py-1 pr-1 pl-4"><code tabIndex={0} className="min-w-0 flex-1 overflow-x-auto text-[clamp(13px,1.2vw,15px)]! leading-7! whitespace-nowrap [scrollbar-width:none]">{text}</code>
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
          <div><h2 className="text-[clamp(26px,2.8vw,38px)] leading-[1.1] font-semibold tracking-[-0.035em]">of {sum("attacks")} attacks stopped</h2><p className="mt-3 max-w-[40ch] text-[16px] leading-6 text-white/65">On <a className="text-white underline underline-offset-4" href="https://github.com/ethz-spylab/agentdojo">AgentDojo</a>, a public test, assuming every attack fools the model completely. {sum("alone")} of {sum("tasks")} normal tasks needed no question. <a className="text-white underline underline-offset-4" href="#docs/proof">All results</a></p></div>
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
      <div className="mt-10 [&>div_a]:bg-white/10! [&>div_a]:shadow-none! [&_button]:bg-white! [&_button]:text-ink!">{children}</div>
    </section>
  );
}

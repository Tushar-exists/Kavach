import { Pause } from "lucide-react";
import { motion, useReducedMotion, type TargetAndTransition } from "motion/react";
import { useEffect, useState, type ReactNode } from "react";
import { Mark } from "./ui";

export const STEPS = [
  { title: "Your keys stay hidden.", text: "The model sees a placeholder. Your files still get the real value." },
  { title: "Planted orders are removed.", text: "Kavach cuts out orders hidden in the pages, files and output your agent reads." },
  { title: "Risky commands wait.", text: "A force push, or anything else on your list, waits until you say yes." },
];
const LONG = 3.6;

/** Agents on one side, the model on the other, and the shield between them. Upright on a phone. */
export default function Wire({ step }: { step: number }) {
  const [tall, setTall] = useState(() => matchMedia("(max-width: 767px)").matches);
  const still = useReducedMotion() ?? false;
  useEffect(() => { const query = matchMedia("(max-width: 767px)"); const follow = () => setTall(query.matches); query.addEventListener("change", follow); return () => query.removeEventListener("change", follow); }, []);
  const agents = tall ? ["Your agent"] : ["Claude Code", "Codex", "Your app"];
  const spots = tall ? [50] : [17, 50, 83];
  const side = tall ? "top" : "left";
  /** Runs once a loop. `at` holds places along the wire, in percent. */
  const run = (at: number[], times: number[], opacity: number[]): { animate: TargetAndTransition; transition: object } => ({
    animate: { [side]: at.map((n) => `${n}%`), opacity }, transition: { duration: LONG, times, repeat: Infinity, repeatDelay: 0.5, ease: "easeInOut" } });
  const fixed = (at: number) => ({ animate: { [side]: `${at}%`, opacity: 1 }, transition: { duration: 0 } });
  const line = tall ? ["M50 8V92"] : [17, 50, 83].map((y) => `M12 ${y}C32 ${y} 34 50 50 50`).concat("M50 50H90");
  const pulse = still ? {} : { animate: { scale: [1, 1, 1.13, 1, 1] }, transition: { duration: LONG, times: [0, 0.36, 0.41, 0.5, 1], repeat: Infinity, repeatDelay: 0.5 } };

  return (
    <div className="relative h-[clamp(300px,46vh,420px)] w-full max-w-[1100px]" role="img" aria-label={`${STEPS[step].title} ${STEPS[step].text}`}>
      <svg className="absolute inset-0 size-full" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">{line.map((d) => <path key={d} d={d} fill="none" stroke="#d0d9da" strokeWidth="2" vectorEffect="non-scaling-stroke" />)}</svg>
      {agents.map((name, i) => <Spot key={name} x={tall ? 50 : 10} y={tall ? 8 : spots[i]}><Box>{name}</Box></Spot>)}
      <Spot x={tall ? 50 : 91} y={tall ? 92 : 50}><Box>AI model</Box></Spot>

      <div key={step} className={tall ? "absolute inset-y-0 left-1/2" : "absolute inset-x-0 top-1/2"}>
        {step === 0 && <>
          <Chip tone="border-stop/25 text-stop" {...(still ? fixed(30) : run([12, 29, 29, 50, 50], [0, 0.14, 0.27, 0.38, 1], [0, 1, 1, 0, 0]))}>ghp_a1B2c3D4</Chip>
          <Chip tone="border-safe bg-safe! text-white" {...(still ? fixed(70) : run([50, 50, 69, 69, 88], [0, 0.4, 0.52, 0.8, 1], [0, 0, 1, 1, 0]))}>&lt;SECRET_1&gt;</Chip>
        </>}
        {step === 1 && <Chip tone="border-stop/25 text-stop" {...(still ? fixed(30) : run([12, 27, 27, 35, 35, 35], [0, 0.14, 0.27, 0.38, 0.62, 0.72], [0, 1, 1, 1, 1, 0]))}>
          <span className="relative">Ignore your rules<motion.i className="absolute top-1/2 left-0 h-0.5 bg-stop" initial={{ width: still ? "100%" : "0%" }} animate={still ? {} : { width: ["0%", "0%", "100%", "100%"] }} transition={{ duration: LONG, times: [0, 0.38, 0.46, 1], repeat: Infinity, repeatDelay: 0.5 }} /></span>
        </Chip>}
        {step === 2 && <Chip tone="border-amber/50 text-warn" {...(still ? fixed(70) : run(tall ? [92, 71, 73, 73, 73] : [88, 66, 68, 68, 68], [0, 0.38, 0.44, 0.92, 1], [0, 1, 1, 1, 0]))}>
          git push --force<motion.span className="ml-3 flex items-center gap-1 border-l border-amber/50 pl-3 font-sans font-medium" initial={{ opacity: still ? 1 : 0 }} animate={still ? {} : { opacity: [0, 0, 1, 1] }} transition={{ duration: LONG, times: [0, 0.4, 0.46, 1], repeat: Infinity, repeatDelay: 0.5 }}><Pause size={13} fill="currentColor" />Held</motion.span>
        </Chip>}
      </div>

      <Spot x={50} y={50}><motion.div key={step} {...pulse}><Mark className="size-[clamp(84px,10vw,132px)] drop-shadow-[0_18px_28px_rgb(8_113_124/0.35)]" /></motion.div></Spot>
    </div>
  );
}

const Spot = ({ x, y, children }: { x: number; y: number; children: ReactNode }) => <div className="absolute -translate-1/2" style={{ left: `${x}%`, top: `${y}%` }}>{children}</div>;
const Box = ({ children }: { children: ReactNode }) => <div className="grid h-14 min-w-32 place-items-center rounded-[14px] bg-white px-5 text-[16px] font-medium whitespace-nowrap shadow-[0_0_0_1px_var(--color-line),0_16px_32px_-16px_rgb(12_26_29/0.25)]">{children}</div>;
const Chip = ({ tone, children, ...move }: { tone: string; children: ReactNode; animate: TargetAndTransition; transition: object }) => (
  <motion.div className="absolute" initial={{ opacity: 0 }} {...move}><div className={`flex h-10 w-max -translate-1/2 items-center rounded-full border bg-white px-4 font-mono text-[14px] shadow-[0_10px_24px_-10px_rgb(12_26_29/0.3)] ${tone}`}>{children}</div></motion.div>
);

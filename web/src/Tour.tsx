import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState } from "react";
import { SPRING } from "./motion";
import { Button } from "./ui";

/** Each stop points at an element marked data-tour on a real page. */
const STOPS = [
  { page: "project", at: "problems", title: "What's wrong in your project", text: "Open a problem to see the line and the fix." },
  { page: "agents", at: "connect", title: "Put your agents behind Kavach", text: "Three steps for Claude Code, Codex or your own app." },
  { page: "try", at: "verdict", title: "See an attack stopped", text: "You never typed this address, so the email is held." },
  { page: "rules", at: "rules", title: "One set of rules", text: "Your project and your agents both follow it." },
];

const WIDE = 340;
const TALL = 200;
const PAD = 8;
interface Box { x: number; y: number; w: number; h: number }

/** Beside the target if there is room, else under or over it, else over its corner. */
function place(box: Box | null): { left: number; top: number } {
  const [w, h] = [innerWidth, innerHeight];
  if (w < 768 || !box) return { left: Math.max(16, (w - WIDE) / 2), top: h - TALL - (w < 768 ? 84 : 32) };
  const level = Math.min(Math.max(16, box.y), h - TALL - 24);
  if (box.x + box.w + WIDE + 32 < w) return { left: box.x + box.w + 20, top: level };
  if (box.x - WIDE - 32 > 0) return { left: box.x - WIDE - 20, top: level };
  const left = Math.min(Math.max(16, box.x), w - WIDE - 24);
  if (box.y + box.h + TALL + 24 < h) return { left, top: box.y + box.h + 20 };
  if (box.y - TALL - 24 > 0) return { left, top: box.y - TALL - 20 };
  return { left: w - WIDE - 40, top: h - TALL - 32 };
}

export function Tour({ onClose }: { onClose: () => void }) {
  const [step, setStep] = useState(0);
  const [box, setBox] = useState<Box | null>(null);
  const next = useRef<HTMLButtonElement>(null);
  const stop = STOPS[step];
  const last = step === STOPS.length - 1;

  useEffect(() => {
    if (location.hash !== `#${stop.page}`) location.hash = stop.page;
    let frame = 0;
    let shown = false;
    const follow = () => {
      const target = [...document.querySelectorAll<HTMLElement>(`[data-tour="${stop.at}"]`)].find((node) => node.offsetWidth);
      if (target && !shown) {
        shown = true;
        target.scrollIntoView({ block: innerWidth < 768 ? "start" : "center", behavior: "smooth" });
        next.current?.focus({ preventScroll: true });
      }
      const at = target?.getBoundingClientRect();
      setBox((old) => (!at ? null : old && Math.abs(old.x - at.x) + Math.abs(old.y - at.y) + Math.abs(old.w - at.width) + Math.abs(old.h - at.height) < 1 ? old : { x: at.x, y: at.y, w: at.width, h: at.height }));
      frame = requestAnimationFrame(follow);
    };
    frame = requestAnimationFrame(follow);
    return () => cancelAnimationFrame(frame);
  }, [stop]);

  useEffect(() => {
    const leave = (event: KeyboardEvent) => { if (event.key === "Escape") onClose(); };
    addEventListener("keydown", leave);
    return () => removeEventListener("keydown", leave);
  }, [onClose]);

  return (
    <motion.div className="pointer-events-none fixed inset-0 z-40 overflow-hidden" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
      <motion.div className="absolute rounded-[20px] shadow-[0_0_0_200vmax_rgb(12_26_29/0.45)]" initial={false}
        animate={box ? { left: box.x - PAD, top: box.y - PAD, width: box.w + PAD * 2, height: box.h + PAD * 2 } : { left: innerWidth / 2, top: innerHeight / 2, width: 0, height: 0 }} transition={{ ...SPRING, stiffness: 260, damping: 32 }} />
      <motion.section role="dialog" aria-label="Guided tour" aria-live="polite" className="pointer-events-auto absolute w-[340px] max-w-[calc(100vw-32px)] rounded-2xl bg-white p-5 shadow-float" initial={false} animate={place(box)} transition={{ ...SPRING, stiffness: 260, damping: 32 }}>
        <div className="mb-3 flex items-center gap-1" aria-label={`Step ${step + 1} of ${STOPS.length}`} role="img">{STOPS.map((s, i) => <motion.i key={s.title} className="h-1.5 rounded-full" animate={{ width: i === step ? 22 : 6, backgroundColor: i <= step ? "#0c1a1d" : "#dde3e4" }} transition={SPRING} />)}</div>
        <AnimatePresence mode="wait" initial={false}>
          <motion.div key={step} initial={{ opacity: 0, x: 12 }} animate={{ opacity: 1, x: 0 }} exit={{ opacity: 0, x: -12 }} transition={{ duration: 0.16 }}>
            <h2 className="text-[18px] leading-6 font-semibold">{stop.title}</h2><p className="mt-1.5 min-h-[42px] text-soft">{stop.text}</p>
          </motion.div>
        </AnimatePresence>
        <div className="mt-4 flex items-center gap-2">
          <button className="mr-auto text-soft hover:text-ink" onClick={onClose}>{last ? "" : "Skip"}</button>
          {step > 0 && <Button onClick={() => setStep(step - 1)}>Back</Button>}
          <button ref={next} className="inline-flex h-[36px] items-center rounded-[9px] bg-ink px-4 font-medium text-white transition-[scale,background-color] duration-150 hover:bg-[#26383c] active:scale-[0.97]" onClick={() => (last ? onClose() : setStep(step + 1))}>{last ? "Done" : "Next"}</button>
        </div>
      </motion.section>
    </motion.div>
  );
}

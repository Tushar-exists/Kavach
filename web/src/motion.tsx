import { animate, motion, useInView, useReducedMotion, type Transition } from "motion/react";
import { useEffect, useRef, type ReactNode } from "react";

export const SPRING: Transition = { type: "spring", stiffness: 420, damping: 38, mass: 0.9 };
export const EASE = [0.16, 1, 0.3, 1] as const;

/** Each word comes up from behind a hidden line, as in the film. */
export const Words = ({ text, delay = 0 }: { text: string; delay?: number }) => (
  <motion.span initial="under" whileInView="up" viewport={{ once: true, amount: 0.4 }} transition={{ staggerChildren: 0.06, delayChildren: delay }}>
    {text.split(" ").map((word, i) => <span key={i}>{i > 0 && " "}<span className="-my-[0.18em] inline-block overflow-clip py-[0.18em]"><motion.span className="inline-block" variants={{ under: { y: "125%" }, up: { y: 0 } }} transition={{ duration: 1, ease: EASE }}>{word}</motion.span></span></span>)}
  </motion.span>
);

/** Comes up into place the first time it is seen. */
export const Rise = ({ order = 0, className, children }: { order?: number; className?: string; children: ReactNode }) => (
  <motion.div className={className} initial={{ opacity: 0, y: 48 }} whileInView={{ opacity: 1, y: 0 }} viewport={{ once: true, margin: "0px 0px -60px" }} transition={{ duration: 1.1, delay: order * 0.1, ease: EASE }}>{children}</motion.div>
);

/** Counts up the first time it is seen. */
export function Count({ value }: { value: number }) {
  const box = useRef<HTMLSpanElement>(null);
  const seen = useInView(box, { once: true });
  const still = useReducedMotion();
  useEffect(() => {
    const node = box.current;
    if (!node || !seen) return;
    if (still) { node.textContent = String(value); return; }
    const run = animate(0, value, { duration: 1.8, ease: EASE, onUpdate: (n) => { node.textContent = String(Math.round(n)); } });
    return () => run.stop();
  }, [value, seen, still]);
  return <><span ref={box} aria-hidden="true" className="tabular-nums">0</span><span className="sr-only">{value}</span></>;
}

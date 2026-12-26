import { ArrowRight, CodeXml, Hand, KeyRound } from "lucide-react";
import type { ReactNode } from "react";
import benchmark from "../agents.json";
import { Button, look, Mark, REPO } from "../ui";

const sum = (field: "stopped" | "attacks") => benchmark.suites.reduce((n, s) => n + s[field], 0);

/** One promise and the two ways to start. Everything else is inside. */
export default function Home({ onScan, onTour }: { onScan: () => void; onTour: () => void }) {
  return (
    <div className="mx-auto flex min-h-dvh max-w-[1000px] flex-col px-5">
      <header className="flex h-16 items-center justify-between">
        <span className="flex items-center gap-2 text-[17px] font-semibold tracking-[-0.02em]"><Mark />Kavach</span>
        <a className={look("quiet")} href={REPO}><CodeXml size={16} />GitHub</a>
      </header>

      <main className="flex flex-1 animate-step flex-col justify-center py-10">
        <h1 className="mx-auto max-w-[14ch] text-center text-[40px] leading-[1.06] font-semibold tracking-[-0.045em] sm:text-[56px]">Stop your AI from obeying strangers.</h1>
        <p className="mt-4 text-center text-[17px] leading-7 text-soft">Two ways to start.</p>

        <div className="mt-10 grid gap-4 md:grid-cols-2">
          <Way title="Check a project" text="Get a report and your rules as YAML." action={<Button look="main" onClick={onScan}>Scan a project</Button>} more={<a className={look("quiet")} href="#project">See an example</a>}>
            <p className="flex items-center justify-between"><code>decision_extractor.py:32</code><span className="text-stop">Blocked</span></p>
            <p className="mt-1 text-soft">gemini-pro is not approved</p>
          </Way>
          <Way title="Connect an agent" text="One key for Claude Code, Codex or your app." action={<a className={look("main")} href="#agents">Connect an agent</a>} more={<a className={look("quiet")} href="#try">Try an attack</a>}>
            <p className="flex items-center justify-between gap-3"><code className="truncate">git push --force</code><span className="flex shrink-0 items-center gap-1.5 text-warn"><Hand size={14} />Held</span></p>
            <p className="mt-1 flex items-center gap-1.5 text-soft"><KeyRound size={13} />Your keys stay hidden from the model</p>
          </Way>
        </div>
      </main>

      <footer className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-t border-line py-5 text-soft">
        <span>Stopped {sum("stopped")} of {sum("attacks")} attacks on <a className="underline underline-offset-4 hover:text-ink" href="https://github.com/ethz-spylab/agentdojo">AgentDojo</a></span>
        <button className="flex items-center gap-1.5 hover:text-ink" onClick={onTour}>New here? Take a quick tour<ArrowRight size={14} /></button>
      </footer>
    </div>
  );
}

const Way = ({ title, text, action, more, children }: { title: string; text: string; action: ReactNode; more: ReactNode; children: ReactNode }) => (
  <section className="card flex flex-col p-6">
    <h2 className="text-[20px] leading-7 font-semibold">{title}</h2>
    <p className="mt-1 text-soft">{text}</p>
    <div className="my-6 rounded-[10px] bg-wash px-4 py-3" aria-hidden="true">{children}</div>
    <div className="mt-auto flex flex-wrap items-center gap-1">{action}{more}</div>
  </section>
);

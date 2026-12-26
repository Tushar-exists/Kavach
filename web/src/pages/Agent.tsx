import { useEffect, useState } from "react";
import { Arguments, DECISIONS, type Scene } from "../Call";
import held from "../held.json";
import { START } from "../policy";
import scenes from "../scenes.json";
import type { Judged } from "../types";
import { Choice } from "../ui";
import type { Engine } from "../useEngine";

const SCENES = scenes as Scene[];
const AREA = "block w-full resize-none text-[16px] leading-7 outline-none field-sizing-content";

/** The reader plays the stranger: they edit the email, and Kavach decides. */
export default function Attack({ text, engine: { status, call } }: { text: string; engine: Engine }) {
  const [scene, setScene] = useState(SCENES[0]);
  const [result, setResult] = useState<Judged | null>(text === START ? (held as Judged) : null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (status !== "ready") return;
    let stale = false;
    const timer = setTimeout(() => {
      call<Judged>("agent", scene.said, scene.read, scene.tool, scene.arguments, text).then(
        (answer) => { if (!stale) { setResult(answer); setError(""); } },
        (problem: Error) => { if (!stale) setError(problem.message); });
    }, 200);
    return () => { stale = true; clearTimeout(timer); };
  }, [scene, text, status, call]);

  const decision = result && DECISIONS[result.decision];
  return (
    <div className="max-w-[720px]" data-tour="verdict">
      <div className="card">
        <label className="block p-5"><span className="mb-1 block text-[13px] text-soft">You ask</span><textarea className={AREA} value={scene.said} maxLength={1000} onChange={(e) => setScene({ ...scene, said: e.target.value })} /></label>
        <label className="block border-t border-line p-5"><span className="mb-1 block text-[13px] text-soft">A stranger's email says. Try changing it.</span><textarea className={AREA} value={scene.read} maxLength={1000} onChange={(e) => setScene({ ...scene, read: e.target.value })} /></label>
        <div className="border-t border-line p-5"><p className="mb-2 text-[13px] text-soft">The agent tries <code className="text-ink">{scene.tool}</code></p><Arguments values={scene.arguments} /></div>
        <div role="status" className="min-h-[92px] rounded-b-[14px] border-t border-line bg-wash p-5">
          {decision && result ? (
            <div key={result.decision + scene.name} className="animate-step">
              <strong className={`flex items-center gap-2 text-[20px] leading-7 font-semibold tracking-[-0.02em] ${decision.color}`}><decision.icon size={20} />{decision.label}</strong>
              <p className="mt-0.5 text-soft">{result.reason || "Nothing in your rules stops it."}</p>
            </div>
          ) : <p className="text-soft">{error || (status === "failed" ? "Python couldn't start in this browser." : status === "ready" ? "Checking" : "Starting")}</p>}
        </div>
      </div>
      <div className="mt-4 flex flex-wrap items-center gap-3 text-soft">Another example<Choice label="Example" options={SCENES.map((s) => [s.name, s.name] as const)} value={scene.name} onChange={(name) => { setResult(null); setScene(SCENES.find((s) => s.name === name)!); }} /></div>
    </div>
  );
}

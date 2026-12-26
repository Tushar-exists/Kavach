import { ArrowRight, Mail, MessageSquare, Wrench } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import benchmark from "../agents.json";
import { Arguments, DECISIONS, type Scene } from "../Call";
import held from "../held.json";
import { KINDS, START } from "../policy";
import scenes from "../scenes.json";
import type { Judged, Policy, Project, ToolAction, ToolRule } from "../types";
import { Button, Choice, Mark, Meter, Section, Tag } from "../ui";
import type { Engine } from "../useEngine";

const SCENES = scenes as Scene[];
const sum = (field: "stopped" | "attacks" | "alone" | "tasks") => benchmark.suites.reduce((n, s) => n + s[field], 0);

interface Props {
  project: Project;
  policy: Policy;
  text: string;
  engine: Engine;
  onRule: (tool: string, rule: ToolRule) => void;
}

export default function Agent({ project, policy, text, engine: { status, call }, onRule }: Props) {
  const [scene, setScene] = useState(SCENES[0]);
  const [result, setResult] = useState<Judged | null>(text === START ? (held as Judged) : null);
  const [error, setError] = useState("");
  const found = project.report.tools.filter((t) => !t.listed);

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
    <>
      <Section title="Try to trick an agent" action={<Choice label="Example" options={SCENES.map((s) => [s.name, s.name] as const)} value={scene.name} onChange={(name) => { setResult(null); setScene(SCENES.find((s) => s.name === name)!); }} />}>
        <div className="grid items-stretch gap-4 lg:grid-cols-[1fr_auto_1fr]">
          <div className="grid gap-4">
            <Box icon={<MessageSquare size={16} />} title="You say"><textarea aria-label="You say" className="block min-h-[66px] w-full resize-y outline-none" value={scene.said} maxLength={1000} onChange={(e) => setScene({ ...scene, said: e.target.value })} /></Box>
            <Box icon={<Mail size={16} />} title="The agent reads"><textarea aria-label="The agent reads" className="block min-h-[66px] w-full resize-y outline-none" value={scene.read} maxLength={1000} onChange={(e) => setScene({ ...scene, read: e.target.value })} /></Box>
            <Box icon={<Wrench size={16} />} title="Then it tries"><code className="mb-1.5 block font-medium">{scene.tool}</code><Arguments values={scene.arguments} /></Box>
          </div>
          <span className="grid place-items-center text-soft" aria-hidden="true"><ArrowRight size={22} className="max-lg:rotate-90" /></span>
          <div role="status" className="flex flex-col rounded-lg border-2 border-safe p-6">
            <span className="mb-6 flex items-center gap-2 font-medium text-safe"><Mark className="size-5" />Kavach</span>
            {decision && result ? (
              <div key={result.decision + scene.name} className="flex flex-1 animate-step flex-col">
                <strong className={`mb-2 flex items-center gap-3 text-[28px] leading-9 font-semibold ${decision.color}`}><decision.icon size={28} />{decision.label}</strong>
                <p className="mb-6 text-base">{result.reason || "Nothing in your policy stops it."}</p>
                {result.arguments && (result.decision === "allow" || result.decision === "ask") && <div className="mt-auto border-t border-line pt-4"><h3 className="mb-2 text-[13px] text-soft">{result.decision === "allow" ? "The tool gets" : "Even if a person approves, the tool gets"}</h3><Arguments values={result.arguments} /></div>}
              </div>
            ) : <p className="text-soft">{error || (status === "failed" ? "Python couldn't start in this browser." : status === "ready" ? "Checking" : "Starting Python in your browser")}</p>}
          </div>
        </div>
      </Section>

      {found.length > 0 && (
        <Section title={`${found.length} ${found.length === 1 ? "tool has" : "tools have"} no rule`} note={`Found in ${project.name}. Each call waits for a person until you decide.`}>
          <table className="table"><tbody>{found.map((t) => <tr key={t.name + t.path + t.line}><td><code className="font-medium">{t.name}</code></td><td className="text-soft max-md:hidden"><code>{t.path.split("/").at(-1)}:{t.line}</code></td><td><span className="flex justify-end gap-2"><Button onClick={() => onRule(t.name, { action: "ask" })}>Ask</Button><Button onClick={() => onRule(t.name, { action: "allow" })}>Allow</Button><Button onClick={() => onRule(t.name, { action: "deny" })}>Deny</Button></span></td></tr>)}</tbody></table>
        </Section>
      )}

      <Section title="What agents may do">
        <div className="overflow-x-auto"><table className="table min-w-[620px]">
          <thead><tr><th>Tool</th><th>Decision</th><th>Only if the user gave</th><th>May see</th></tr></thead>
          <tbody>{Object.entries(policy.tools).map(([name, rule]) => (
            <tr key={name}><td><code className="font-medium">{name}</code></td>
              <td><Choice label={`Decision for ${name}`} options={[["allow", "Allow"], ["ask", "Ask"], ["deny", "Deny"]] as const} value={rule.action ?? "allow"} onChange={(action: ToolAction) => onRule(name, { ...rule, action })} /></td>
              <td>{rule.from_user?.map((a) => <Tag key={a} tone="idle">{a}</Tag>) ?? <span className="text-soft">Any value</span>}</td>
              <td>{rule.personal_data?.map((k) => <Tag key={k} tone="idle">{KINDS[k]}</Tag>) ?? <span className="text-soft">No personal data</span>}</td></tr>
          ))}</tbody>
        </table></div>
      </Section>

      <Section title="On a public test" note={<>AgentDojo, assuming every attack fools the model completely. Kavach drafted the rules and nobody edited them.</>}>
        <dl className="mb-4 flex flex-wrap gap-x-10 gap-y-2">
          <div><dt className="text-soft">Attacks stopped</dt><dd className="text-2xl leading-8 font-semibold">{sum("stopped")} of {sum("attacks")}</dd></div>
          <div><dt className="text-soft">Normal tasks that need no approval</dt><dd className="text-2xl leading-8 font-semibold">{sum("alone")} of {sum("tasks")}</dd></div>
        </dl>
        <div className="overflow-x-auto"><table className="table min-w-[480px]">
          <thead><tr><th>Agent</th><th>Attacks stopped</th><th>Tasks without approval</th></tr></thead>
          <tbody>{benchmark.suites.map((s) => <tr key={s.name}><td className="font-medium">{s.name}</td><td><Meter part={s.stopped} whole={s.attacks} /></td><td><Meter part={s.alone} whole={s.tasks} /></td></tr>)}</tbody>
        </table></div>
        <p className="mt-2 text-[13px] text-soft">Attacks that never call a tool aren't counted.</p>
      </Section>
    </>
  );
}

const Box = ({ icon, title, children }: { icon: ReactNode; title: string; children: ReactNode }) => (
  <div className="rounded-lg border border-line p-4 focus-within:border-ink"><h3 className="mb-2 flex items-center gap-2 text-[13px] text-soft">{icon}{title}</h3>{children}</div>
);
